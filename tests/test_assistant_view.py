"""Tests for the Streamlit AI Heritage Assistant view.

Every test uses an isolated temporary SQLite database. Rendering tests drive the
view through ``streamlit.testing.v1.AppTest``. No test reads or writes the real
project database, configures a real Gemini key, or makes a network request.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import config
import database
import seed_data
from heritagevault.views.assistant import (
    EXAMPLE_QUESTIONS,
    MAX_HISTORY_ENTRIES,
    append_history_entry,
    build_history_entry,
    sanitize_markdown,
)

AS_OF_STR = "2026-06-30"
HISTORY_FIELDS = {
    "question",
    "answer",
    "status",
    "citations",
    "fallback",
    "timestamp",
}


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _disable_real_gemini(monkeypatch):
    """Make an accidental real Gemini call impossible by default."""
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")


@pytest.fixture()
def seeded_db(tmp_path):
    """Create a fresh, fully seeded database for each test."""
    path = tmp_path / "assistant_view.db"
    database.init_database(path)
    seed_data.seed_database(path)
    return path


class FakeResponse:
    """Minimal stand-in for a Gemini GenerateContentResponse."""

    def __init__(self, text=None):
        self.text = text


class FakeModels:
    """Record calls and return or raise a configured result."""

    def __init__(self, response=None, exc=None):
        self.response = response
        self.exc = exc
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append(
            {"model": model, "contents": contents, "config": config}
        )
        if self.exc is not None:
            raise self.exc
        return self.response


class FakeClient:
    """Minimal stand-in for ``google.genai.Client``."""

    def __init__(self, text=None, exc=None):
        self.models = FakeModels(
            response=FakeResponse(text) if text is not None else None,
            exc=exc,
        )


def _run_view(db_path=None, as_of=None, client=None):
    """Self-contained AppTest script for the assistant view."""
    from heritagevault.views.assistant import render_ai_assistant

    render_ai_assistant(db_path=db_path, as_of=as_of, client=client)


def _app(db_path, client=None, as_of=AS_OF_STR):
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_function(
        _run_view,
        kwargs={
            "db_path": str(db_path) if db_path is not None else None,
            "as_of": as_of,
            "client": client,
        },
        default_timeout=30,
    )
    app.run()
    return app


def _submit(app, question):
    """Fill the form and submit it once."""
    app.text_area[0].set_value(question)
    app.form_submit_button[0].click().run()
    return app


def _markdown_text(app) -> str:
    return "\n".join(str(node.value) for node in app.markdown)


def _history(app):
    return list(app.session_state["assistant_history"])


def _values(nodes) -> str:
    return "\n".join(str(node.value) for node in nodes)


# ---------------------------------------------------------------------------
# Rendering and privileged-control boundaries
# ---------------------------------------------------------------------------
def test_view_renders_core_sections(seeded_db):
    app = _app(seeded_db)

    assert not app.exception
    rendered = _markdown_text(app)
    assert "AI Heritage Assistant" in rendered
    assert "Ask the collection" in rendered
    assert "Conversation" in rendered
    assert "Verified" not in rendered  # no answer yet
    assert "Example questions" in _values(app.caption)

    assert len(app.text_area) == 1
    assert app.text_area[0].key == "assistant_question"
    assert len(app.form_submit_button) == 1

    labels = [button.label for button in app.button]
    for example in EXAMPLE_QUESTIONS:
        assert example in labels
    assert "Clear conversation" in labels


def test_view_exposes_no_privileged_parameters(seeded_db):
    app = _app(seeded_db)

    assert len(app.text_input) == 0
    assert len(app.number_input) == 0
    assert len(app.selectbox) == 0
    assert len(app.text_area) == 1


# ---------------------------------------------------------------------------
# Submission paths
# ---------------------------------------------------------------------------
def test_valid_question_uses_deterministic_fallback(seeded_db):
    app = _app(seeded_db)
    question = "Which artifacts are at the highest conservation risk?"

    _submit(app, question)

    assert not app.exception
    history = _history(app)
    assert len(history) == 1
    entry = history[0]
    assert entry["question"] == question
    assert entry["status"] == "unavailable"
    assert entry["fallback"] is True
    assert set(entry) == HISTORY_FIELDS

    rendered = _markdown_text(app)
    assert "Database-generated summary" in rendered
    assert "Deterministic database summary" in rendered
    assert "Verified sources" not in rendered or entry["citations"]


def test_invalid_question_shows_validation_feedback(seeded_db):
    app = _app(seeded_db)

    _submit(app, "ab")

    assert not app.exception
    entry = _history(app)[0]
    assert entry["status"] == "invalid"
    assert "at least" in _values(app.warning).lower()
    assert "Traceback" not in _markdown_text(app)


def test_successful_mocked_response_displays_answer_and_citations(seeded_db):
    client = FakeClient(
        text="Accession HV-0003 is in good condition [artifact:3]."
    )
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about accession number HV-0003.")

    assert not app.exception
    entry = _history(app)[0]
    assert entry["status"] == "ok"
    assert entry["fallback"] is False
    assert [citation.token for citation in entry["citations"]] == ["[artifact:3]"]
    assert set(entry) == HISTORY_FIELDS
    assert len(client.models.calls) == 1

    rendered = _markdown_text(app)
    assert "Accession HV-0003 is in good condition" in rendered
    assert "[artifact:3]" in rendered
    assert "Verified sources" in rendered
    assert "AI-generated" in rendered
    assert "no verified citations" not in _values(app.warning).lower()


def test_no_citation_answer_is_labelled_uncited(seeded_db):
    client = FakeClient(text="This answer deliberately has no citations.")
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about accession number HV-0003.")

    entry = _history(app)[0]
    assert entry["status"] == "ok"
    assert entry["citations"] == ()
    warnings = _values(app.warning).lower()
    assert "no verified citations" in warnings
    assert "uncited" in warnings


def test_invalid_citation_tokens_are_removed_and_flagged(seeded_db):
    client = FakeClient(text="A claim with a fabricated source [artifact:99999].")
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about accession number HV-0003.")

    entry = _history(app)[0]
    assert entry["status"] == "ok"
    assert "[unverified citation removed]" in entry["answer"]
    assert "[unverified citation removed]" in _markdown_text(app)
    assert "could not be verified" in _values(app.warning).lower()


def test_api_error_shows_safe_notice_and_fallback(seeded_db):
    client = FakeClient(exc=RuntimeError("upstream boom"))
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about accession number HV-0003.")

    assert not app.exception
    entry = _history(app)[0]
    assert entry["status"] == "error"
    assert entry["fallback"] is True
    assert "could not complete" in _values(app.error).lower()

    rendered = _markdown_text(app)
    assert "Database-generated summary" in rendered
    assert "Traceback" not in rendered


def test_empty_response_shows_helpful_message(seeded_db):
    app = _app(seeded_db)

    _submit(app, "zzzzzz")

    entry = _history(app)[0]
    assert entry["status"] == "empty"
    assert "No artifact records matched" in _values(app.info)


def test_missing_database_is_reported_and_not_created(tmp_path):
    missing = tmp_path / "does_not_exist.db"
    app = _app(missing)

    _submit(app, "Tell me about accession number HV-0003.")

    assert not app.exception
    assert not missing.exists()
    entry = _history(app)[0]
    assert entry["status"] == "unavailable"
    assert entry["fallback"] is True
    assert "HeritageVault database not found" in _markdown_text(app)
    assert "unavailable" in _values(app.info).lower()


# ---------------------------------------------------------------------------
# History, duplicate prevention and data protection
# ---------------------------------------------------------------------------
def test_clear_history_removes_entries(seeded_db):
    app = _app(seeded_db)
    _submit(app, "Give me a collection overview.")
    assert len(_history(app)) == 1

    clear = next(
        button for button in app.button if button.label == "Clear conversation"
    )
    clear.click().run()

    assert not app.exception
    assert _history(app) == []
    assert "No conversation yet" in _values(app.info)


def test_history_is_bounded_and_stores_only_display_fields():
    history = []
    for index in range(MAX_HISTORY_ENTRIES + 3):
        history = append_history_entry(
            history,
            build_history_entry(
                f"question {index}",
                status="ok",
                answer=f"answer {index}",
                citations=(),
                fallback=False,
                timestamp="2026-06-30T12:00:00+00:00",
            ),
        )

    assert len(history) == MAX_HISTORY_ENTRIES
    assert history[0]["question"] == f"question {MAX_HISTORY_ENTRIES + 2}"
    assert history[-1]["question"] == "question 3"
    assert all(set(entry) == HISTORY_FIELDS for entry in history)
    assert all("context" not in entry for entry in history)


def test_duplicate_submission_is_prevented(seeded_db):
    client = FakeClient(text="Accession HV-0003 is recorded [artifact:3].")
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about accession number HV-0003.")
    assert len(client.models.calls) == 1
    assert len(_history(app)) == 1

    app.run()

    assert len(client.models.calls) == 1
    assert len(_history(app)) == 1


def test_api_key_is_never_rendered(seeded_db, monkeypatch):
    secret = "test-secret-key-value-0123456789"
    monkeypatch.setattr(config, "GEMINI_API_KEY", secret)
    monkeypatch.setattr(config, "ENABLE_LIVE_GEMINI", "true")

    app = _app(seeded_db)

    assert not app.exception
    assert secret not in _markdown_text(app)
    assert secret not in _values(app.caption)
    assert "Gemini live enabled" in _markdown_text(app)


# ---------------------------------------------------------------------------
# Malicious content
# ---------------------------------------------------------------------------
def test_malicious_content_is_neutralised(seeded_db):
    client = FakeClient(
        text=(
            "<script>alert(1)</script> "
            "<img src=x onerror=alert(1)> "
            "[click](javascript:alert(1)) "
            "![external](http://example.com/x.png)"
        )
    )
    app = _app(seeded_db, client=client)

    _submit(app, "Tell me about HV-0003 <script>alert(2)</script>")

    assert not app.exception
    rendered = _markdown_text(app).lower()
    assert "<script>" not in rendered
    assert "<img" not in rendered
    assert "javascript:" not in rendered
    assert "![" not in rendered


def test_sanitize_markdown_removes_images_and_dangerous_links():
    value = sanitize_markdown(
        "<script>alert(1)</script> "
        "![x](http://example.com/x.png) "
        "[click](javascript:alert(1))"
    )

    assert "<script>" not in value
    assert "![" not in value
    assert "http://example.com" not in value
    assert "javascript:" not in value.lower()
    assert "click" in value

    reference = sanitize_markdown("[ref]: javascript:alert(1)")
    assert "javascript:" not in reference.lower()
    assert "blocked-scheme" in reference


# ---------------------------------------------------------------------------
# Existing application shell
# ---------------------------------------------------------------------------
def test_existing_dashboard_still_renders(monkeypatch, seeded_db):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(config, "DATABASE_PATH", seeded_db)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60)
    app.run()

    assert not app.exception
    rendered = _markdown_text(app)
    assert "Collection at a glance" in rendered
    assert "Smart Artifact Catalog" in rendered
    assert "Explainable artifact risk" in rendered
    assert "AI Heritage Assistant" in rendered
