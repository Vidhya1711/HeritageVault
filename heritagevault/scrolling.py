"""Scroll the Streamlit page to a section after a button rerun.

Streamlit reruns the script from the top, so a detail panel rendered below a
long list is easy to miss. These helpers place a stable anchor and, once,
scroll the page's own scroll container to that anchor after the section has
been rendered. The pending flag is cleared immediately so later widget
reruns do not scroll again.

Each request carries a nonce so repeated clicks (including repeated clicks for
the same target) produce a fresh component render and execute the scroll JS
again. The nonce is consumed when the scroll is performed.
"""

from __future__ import annotations

import json
import re
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

_ANCHOR_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,80}$")


def _nonce_key(state_key: str) -> str:
    return f"__scroll_nonce__{state_key}"


def request_scroll(state_key: str, anchor_id: str) -> None:
    """Register a one-shot scroll request for ``anchor_id``.

    A monotonic per-key nonce is stored alongside the request so that every
    button click creates a fresh request, even when the target anchor is the
    same as the previous request.
    """
    if not _ANCHOR_ID.fullmatch(anchor_id):
        raise ValueError(f"Invalid scroll anchor: {anchor_id}")
    nonce = int(st.session_state.get(_nonce_key(state_key), 0)) + 1
    st.session_state[_nonce_key(state_key)] = nonce
    st.session_state[state_key] = {"anchor": anchor_id, "nonce": nonce}


def render_anchor(anchor_id: str) -> None:
    """Render an empty marker the page can scroll to."""
    if not _ANCHOR_ID.fullmatch(anchor_id):
        raise ValueError(f"Invalid scroll anchor: {anchor_id}")
    st.markdown(f'<div id="{anchor_id}"></div>', unsafe_allow_html=True)


def _normalize_request(value: Any, anchor_id: str) -> int | None:
    """Return the request nonce when ``value`` targets ``anchor_id``."""
    if value == anchor_id:
        # Backward-compatible string format.
        return 0
    if isinstance(value, dict) and value.get("anchor") == anchor_id:
        nonce = value.get("nonce", 0)
        try:
            return int(nonce)
        except (TypeError, ValueError):
            return 0
    return None


def scroll_to(anchor_id: str, nonce: int | str = 0) -> None:
    """Scroll the visible Streamlit container to ``anchor_id`` after paint."""
    if not _ANCHOR_ID.fullmatch(anchor_id):
        return
    target = json.dumps(anchor_id)
    request_nonce = json.dumps(str(nonce))
    components.html(
        f"""
        <script>
        (function () {{
          const anchorId = {target};
          const requestNonce = {request_nonce}; // unique per click to force remount
          const doc = window.parent.document;
          function scrollParent(el) {{
            const view = el.ownerDocument.defaultView;
            let node = el.parentElement;
            while (node) {{
              const style = view.getComputedStyle(node);
              const overflow = style.overflowY;
              if ((overflow === "auto" || overflow === "scroll")
                  && node.scrollHeight > node.clientHeight + 2) {{
                return node;
              }}
              node = node.parentElement;
            }}
            return doc.querySelector('[data-testid="stMain"]') || doc.scrollingElement;
          }}
          function go() {{
            const el = doc.getElementById(anchorId);
            if (!el) return false;
            const parent = scrollParent(el);
            if (!parent) {{
              el.scrollIntoView({{behavior: "smooth", block: "start"}});
              return true;
            }}
            const nextTop = parent.scrollTop
              + el.getBoundingClientRect().top
              - parent.getBoundingClientRect().top
              - 12;
            parent.scrollTo({{top: Math.max(0, nextTop), behavior: "smooth"}});
            return true;
          }}
          if (!go()) {{
            let tries = 0;
            const timer = window.setInterval(function () {{
              tries += 1;
              if (go() || tries >= 25) window.clearInterval(timer);
            }}, 80);
          }}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def scroll_if_requested(state_key: str, anchor_id: str) -> None:
    """Scroll once when ``state_key`` targets ``anchor_id``, then clear it."""
    nonce = _normalize_request(st.session_state.get(state_key), anchor_id)
    if nonce is None:
        return
    st.session_state.pop(state_key, None)
    scroll_to(anchor_id, nonce=nonce)
