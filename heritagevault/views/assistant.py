"""Streamlit view for the read-only HeritageVault AI Heritage Assistant.

The view is intentionally standalone: it does not configure the page, apply the
theme, or touch the sidebar. The hosting page owns the application shell and
calls :func:`render_ai_assistant` where the assistant should appear.

Security properties
-------------------
* Assistant answers and user questions are rendered with ``st.markdown`` and
  ``unsafe_allow_html=False``.
* Raw HTML is escaped, and Markdown images and dangerous URI schemes are
  neutralised before rendering.
* The view never accepts an API key, database path, model identifier or Gemini
  client from the browser. The optional ``db_path``, ``as_of`` and ``client``
  arguments exist only for automated tests and are never rendered as controls.
* Conversation history is bounded and stores only the question, answer, status,
  verified citations, fallback indicator and timestamp. The retrieval context
  is never stored.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import streamlit as st

import config
from heritagevault import components as ui
from heritagevault.services.assistant import answer_question

MAX_HISTORY_ENTRIES = 12
MAX_CITATION_DISPLAY = 12

EXAMPLE_QUESTIONS: tuple[str, ...] = (
    "Which artifacts are at the highest conservation risk?",
    "Tell me about accession number HV-0003.",
    "Summarise visitor attendance for the last 30 days.",
    "Give me a collection overview.",
    "Show me artifacts in the Sculpture category.",
)

STATUS_META: dict[str, tuple[str, str]] = {
    "ok": ("Answer", "ok"),
    "invalid": ("Invalid question", "danger"),
    "unavailable": ("Service unavailable", "gold"),
    "error": ("Service error", "danger"),
    "empty": ("No matching records", "gold"),
}

KIND_LABELS: dict[str, str] = {
    "artifact": "Artifact",
    "conservation": "Conservation record",
    "restoration": "Restoration record",
    "exhibition": "Exhibition",
}

SAFE_ERROR_ANSWER = (
    "The assistant could not complete this request. Please try again, or ask a "
    "simpler question about a specific artifact, accession number, or "
    "collection statistic."
)

_HISTORY_KEY = "assistant_history"
_PENDING_KEY = "assistant_pending_question"
_QUESTION_KEY = "assistant_question"

# ---------------------------------------------------------------------------
# Markdown / HTML hardening
# ---------------------------------------------------------------------------
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FORMAT_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# Inline and reference-style images are never rendered; the alt text is kept.
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((?:[^()\n]|\([^()]*\))*\)")
_REF_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\[[^\]]*\]")
# Links whose target uses a script or local-file scheme lose their target.
_DANGEROUS_LINK_RE = re.compile(
    r"\[([^\]]*)\]\(\s*(?:javascript|vbscript|data|file)\s*:"
    r"(?:[^()\n]|\([^()]*\))*\)",
    re.IGNORECASE,
)
_REF_DEF_DANGEROUS_RE = re.compile(
    r"(?im)^(\s*\[[^\]]+\]:\s*)(?:javascript|vbscript|data|file)\s*:"
)
_BARE_DANGEROUS_SCHEME_RE = re.compile(r"(?i)\b(?:javascript|vbscript)\s*:")


def sanitize_markdown(value: Any) -> str:
    """Return text that is safe to pass to ``st.markdown(..., unsafe_allow_html=False)``.

    Raw HTML is entity-escaped, images are removed, and script or local-file
    link targets are neutralised. The result remains Markdown for headings,
    emphasis and ordinary http(s) links, but it cannot introduce active HTML or
    a ``javascript:`` link.
    """
    text = str(value or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_RE.sub(" ", text)
    text = _FORMAT_RE.sub("", text)
    text = _IMAGE_RE.sub(r"\1", text)
    text = _REF_IMAGE_RE.sub(r"\1", text)
    text = _DANGEROUS_LINK_RE.sub(r"\1", text)
    text = _REF_DEF_DANGEROUS_RE.sub(r"\1blocked-scheme:", text)
    text = _BARE_DANGEROUS_SCHEME_RE.sub("blocked-scheme:", text)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------------------
# Bounded session history (pure helpers, independently testable)
# ---------------------------------------------------------------------------
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _format_timestamp(value: Any) -> str:
    try:
        moment = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return "Unknown time"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone().strftime("%d %b %Y · %H:%M")


def build_history_entry(
    question: str,
    *,
    status: str,
    answer: str,
    citations: Iterable[Any] = (),
    fallback: bool = False,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Build one bounded history record.

    Exactly six fields are stored: question, answer, status, verified
    citations, fallback indicator and timestamp. The full ``AssistantContext``
    is deliberately excluded.
    """
    return {
        "question": question,
        "answer": answer,
        "status": status,
        "citations": tuple(citations),
        "fallback": bool(fallback),
        "timestamp": timestamp or _now_iso(),
    }


def append_history_entry(
    history: Sequence[dict[str, Any]],
    entry: dict[str, Any],
    limit: int = MAX_HISTORY_ENTRIES,
) -> list[dict[str, Any]]:
    """Return a newest-first history bounded to ``limit`` entries."""
    maximum = max(0, int(limit))
    if maximum == 0:
        return []
    updated = list(history)
    updated.insert(0, dict(entry))
    return updated[:maximum]


def _process_question(
    question: str,
    *,
    db_path: str | Path | None = None,
    as_of: Any = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Call the existing backend and normalise its result for display."""
    try:
        response = answer_question(
            question,
            db_path=db_path,
            as_of=as_of,
            client=client,
        )
    except Exception:
        # The UI boundary never exposes a traceback or internal exception text.
        return build_history_entry(question, status="error", answer=SAFE_ERROR_ANSWER)

    status = str(getattr(response, "status", "error") or "error")
    if status not in STATUS_META:
        status = "error"
    citations = tuple(getattr(response, "citations", ()) or ())
    return build_history_entry(
        question,
        status=status,
        answer=str(getattr(response, "answer", "") or ""),
        citations=citations,
        fallback=bool(getattr(response, "fallback", False)),
    )


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------
def _ensure_state() -> None:
    if _HISTORY_KEY not in st.session_state:
        st.session_state[_HISTORY_KEY] = []
    if _PENDING_KEY not in st.session_state:
        st.session_state[_PENDING_KEY] = None


def _status_chip(status: str) -> str:
    label, tone = STATUS_META.get(status, ("Unknown status", ""))
    return ui.chip(label, tone)


def _citation_markdown(citation: Any) -> str:
    """Render one verified citation as safe Markdown."""
    kind = str(getattr(citation, "kind", "") or "")
    record_id = getattr(citation, "record_id", "")
    label = sanitize_markdown(getattr(citation, "label", "") or "")
    token = sanitize_markdown(getattr(citation, "token", "") or "")
    kind_label = KIND_LABELS.get(kind, sanitize_markdown(kind))
    return (
        f"- `{token}` — **{kind_label} {sanitize_markdown(record_id)}**: {label}"
    )


def _has_removed_citations(answer: str) -> bool:
    lowered = str(answer or "").lower()
    return "[unverified citation removed]" in lowered or "unverified citation" in lowered


def _render_entry(entry: Any, index: int) -> None:
    if not isinstance(entry, dict):
        return

    status = str(entry.get("status") or "error")
    answer = str(entry.get("answer") or "")
    citations = tuple(entry.get("citations") or ())
    fallback = bool(entry.get("fallback"))
    question = str(entry.get("question") or "")

    label = f"Q{index + 1} · {_format_timestamp(entry.get('timestamp'))}"
    with st.expander(label, expanded=(index == 0)):
        st.markdown(
            f"**Question:** {sanitize_markdown(question)}",
            unsafe_allow_html=False,
        )
        st.markdown(ui.chip_row([_status_chip(status)]), unsafe_allow_html=True)

        if status == "ok":
            st.markdown(sanitize_markdown(answer), unsafe_allow_html=False)
        elif status == "invalid":
            st.warning(sanitize_markdown(answer))
        elif status == "empty":
            st.info(sanitize_markdown(answer))
        elif status == "unavailable":
            st.info(
                "The AI service is currently unavailable. A database summary is "
                "shown below when records are available."
            )
            st.markdown(sanitize_markdown(answer), unsafe_allow_html=False)
        elif status == "error":
            st.error(
                "The AI service could not complete this request. A safe database "
                "summary is shown below when records are available."
            )
            if answer:
                st.markdown(sanitize_markdown(answer), unsafe_allow_html=False)
        else:
            st.error("The assistant returned an unrecognised response.")
            st.markdown(sanitize_markdown(answer), unsafe_allow_html=False)

        if fallback:
            st.markdown(
                ui.chip_row([ui.chip("Deterministic database summary", "gold")]),
                unsafe_allow_html=True,
            )
            st.caption(
                "Generated directly from HeritageVault records without a Gemini "
                "request."
            )
        elif status == "ok":
            st.markdown(
                ui.chip_row([ui.chip("AI-generated", "ok")]),
                unsafe_allow_html=True,
            )

        if _has_removed_citations(answer):
            st.warning(
                "Some citation tokens could not be verified against the retrieved "
                "records and were removed. Check the source records before relying "
                "on those statements."
            )

        if citations:
            st.markdown("**Verified sources**", unsafe_allow_html=False)
            shown = citations[:MAX_CITATION_DISPLAY]
            st.markdown(
                "\n".join(_citation_markdown(citation) for citation in shown),
                unsafe_allow_html=False,
            )
            if len(citations) > len(shown):
                st.caption(
                    f"{len(citations) - len(shown)} additional verified source(s) "
                    "not shown."
                )
        elif status == "ok":
            st.warning(
                "No verified citations were returned for this answer. Treat it as "
                "uncited and check the database before acting on it."
            )


# ---------------------------------------------------------------------------
# Page sections
# ---------------------------------------------------------------------------
def _render_header() -> None:
    st.markdown(
        ui.section_header(
            "AI Heritage Assistant",
            "Ask the collection",
            "Read-only answers grounded in HeritageVault records, with verified "
            "source citations.",
        ),
        unsafe_allow_html=True,
    )

    # Determine Gemini status for UI display.
    enable_live = config.ENABLE_LIVE_GEMINI
    gemini_configured = config.gemini_is_configured()

    chips = [ui.chip("Read-only"), ui.chip("Visitor privacy protected", "ok")]
    if enable_live and gemini_configured:
        chips.insert(0, ui.chip("Gemini live enabled", "ok"))
    elif enable_live and not gemini_configured:
        chips.insert(0, ui.chip("Gemini live requested", "warning"))
    elif not enable_live and gemini_configured:
        chips.insert(0, ui.chip("Gemini key present (live disabled)", "gold"))
    else:
        chips.insert(0, ui.chip("Deterministic fallback mode", "gold"))
    st.markdown(ui.chip_row(chips), unsafe_allow_html=True)

    if enable_live and gemini_configured:
        st.caption(
            "Gemini is live-enabled and configured. Answers are generated from "
            "retrieved records only. The assistant never writes to the database "
            "and never exposes API keys."
        )
    elif not enable_live and gemini_configured:
        st.caption(
            "Gemini key is present but live mode is disabled via "
            "ENABLE_LIVE_GEMINI. Answers use deterministic database summaries. "
            "The assistant never writes to the database and never exposes API keys."
        )
    elif enable_live and not gemini_configured:
        st.caption(
            "Gemini live mode requested but no API key configured. Answers use "
            "deterministic database summaries. The assistant never writes to "
            "the database and never exposes API keys."
        )
    else:
        st.caption(
            "No Gemini API key configured. Answers use deterministic database "
            "summaries. The assistant never writes to the database and never "
            "exposes API keys."
        )

    st.markdown(
        ui.note(
            "Visitor names are never retrieved. Live Gemini is explicitly gated "
            "by the ENABLE_LIVE_GEMINI setting AND a configured API key. Both "
            "conditions must be true for live requests to be permitted. Do not "
            "enable live Gemini for real museum data until the external "
            "data-governance review is complete."
        ),
        unsafe_allow_html=True,
    )


def _render_question_form() -> None:
    with st.form("assistant_question_form", clear_on_submit=True):
        question = st.text_area(
            "Your question",
            placeholder=(
                "e.g. Which artifacts are at the highest conservation risk?"
            ),
            height=100,
            max_chars=500,
            key=_QUESTION_KEY,
        )
        submitted = st.form_submit_button(
            "Ask the assistant",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        cleaned = str(question or "").strip()
        if not cleaned:
            st.warning("Enter a question before asking the assistant.")
            return
        # Staging the question and rerunning guarantees one backend call per
        # submission, even if Streamlit reruns the script for another reason.
        st.session_state[_PENDING_KEY] = cleaned
        st.rerun()


def _render_examples() -> None:
    st.caption("Example questions")
    columns = st.columns(2, gap="small")
    for index, example in enumerate(EXAMPLE_QUESTIONS):
        with columns[index % 2]:
            if st.button(
                example,
                key=f"assistant_example_{index}",
                use_container_width=True,
            ):
                st.session_state[_PENDING_KEY] = example
                st.rerun()


def _render_history() -> None:
    history = list(st.session_state.get(_HISTORY_KEY) or [])
    header_left, header_right = st.columns([3, 1])

    with header_left:
        st.markdown("#### Conversation", unsafe_allow_html=False)
        if history:
            st.caption(
                f"Stored for this session only · {len(history)} of up to "
                f"{MAX_HISTORY_ENTRIES} questions"
            )
        else:
            st.caption(
                "Stored for this session only · up to "
                f"{MAX_HISTORY_ENTRIES} questions"
            )

    with header_right:
        if st.button(
            "Clear conversation",
            key="assistant_clear_history",
            use_container_width=True,
            disabled=not history,
        ):
            st.session_state[_HISTORY_KEY] = []
            st.session_state[_PENDING_KEY] = None
            st.rerun()

    if not history:
        st.info("No conversation yet. Ask a question above or choose an example.")
        return

    for index, entry in enumerate(history):
        _render_entry(entry, index)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def render_ai_assistant(
    db_path: str | Path | None = None,
    as_of: Any = None,
    client: Any | None = None,
) -> None:
    """Render the AI Heritage Assistant.

    Parameters
    ----------
    db_path:
        Optional SQLite database path. Used by tests only and never exposed as
        a UI control. Defaults to ``config.DATABASE_PATH`` inside the backend.
    as_of:
        Optional assessment date for HeritageGuard and visitor windows. Used by
        tests only.
    client:
        Optional pre-built Gemini client used by tests to avoid network calls.
        Never exposed as a UI control. The normal application passes ``None``.
    """
    _ensure_state()
    _render_header()

    pending = st.session_state.get(_PENDING_KEY)
    if pending:
        st.session_state[_PENDING_KEY] = None
        with st.spinner("Searching the collection and composing an answer…"):
            entry = _process_question(
                str(pending),
                db_path=db_path,
                as_of=as_of,
                client=client,
            )
        st.session_state[_HISTORY_KEY] = append_history_entry(
            st.session_state[_HISTORY_KEY],
            entry,
        )

    _render_question_form()
    _render_examples()
    _render_history()


__all__ = [
    "EXAMPLE_QUESTIONS",
    "KIND_LABELS",
    "MAX_CITATION_DISPLAY",
    "MAX_HISTORY_ENTRIES",
    "STATUS_META",
    "append_history_entry",
    "build_history_entry",
    "render_ai_assistant",
    "sanitize_markdown",
]
