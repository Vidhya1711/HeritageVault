"""Reusable HTML presentation helpers for the HeritageVault interface.

These helpers return HTML strings (they do not call Streamlit renderers), which
keeps layout code in the pages readable and consistent across modules.
"""

from __future__ import annotations

import html
from typing import Iterable, Mapping, Sequence

import config
from heritagevault.theme import COLORS


def esc(value: object) -> str:
    """Escape arbitrary values for safe HTML rendering."""
    return html.escape(str(value), quote=True)


def chip(label: str, tone: str = "") -> str:
    """Return an inline status chip. Tone: '', 'gold', 'ok' or 'danger'."""
    tone_class = f" hv-chip-{tone}" if tone else ""
    return f'<span class="hv-chip{tone_class}">{esc(label)}</span>'


def chip_row(chips: Iterable[str]) -> str:
    return '<div class="hv-chip-row">' + "".join(chips) + "</div>"


def hero(eyebrow: str, title_html: str, subtitle: str, chips: Sequence[str] = ()) -> str:
    """Render the page hero with an optional chip row."""
    chips_html = chip_row(chips) if chips else ""
    return f"""
    <section class="hv-hero">
        <div class="hv-eyebrow">{esc(eyebrow)}</div>
        <h1 class="hv-title">{title_html}</h1>
        <div class="hv-rule"></div>
        <p class="hv-subtitle">{esc(subtitle)}</p>
        {chips_html}
    </section>
    """


def metric_card(
    label: str,
    value: str,
    hint: str = "",
    tone: str = "",
) -> str:
    """Return a single dashboard metric card (tone: '', 'warn', 'danger')."""
    tone_class = f" hv-metric-{tone}" if tone else ""
    hint_html = f'<div class="hv-metric-hint">{esc(hint)}</div>' if hint else ""
    parts = [
        f'<div class="hv-metric{tone_class}">',
        f'<div class="hv-metric-label">{esc(label)}</div>',
        f'<div class="hv-metric-value">{esc(value)}</div>',
    ]
    if hint_html:
        parts.append(hint_html)
    parts.append("</div>")
    return "".join(parts)


def metric_grid(cards: Iterable[Mapping[str, str]]) -> str:
    """Render a responsive grid of metric cards."""
    inner = "".join(
        metric_card(
            label=card.get("label", ""),
            value=card.get("value", "—"),
            hint=card.get("hint", ""),
            tone=card.get("tone", ""),
        )
        for card in cards
    )
    return f'<div class="hv-metric-grid">{inner}</div>'


def section_header(eyebrow: str, title: str, caption: str = "") -> str:
    caption_html = f'<div class="hv-section-caption">{esc(caption)}</div>' if caption else ""
    return f"""
    <div class="hv-section">
        <div class="hv-section-eyebrow">{esc(eyebrow)}</div>
        <div class="hv-section-title">{esc(title)}</div>
        {caption_html}
    </div>
    """


def kv_rows(rows: Sequence[tuple[str, str, str]]) -> str:
    """Render key/value rows. Each row is ``(key, value, tone)``.

    Tone values: '', 'gold', 'ok', 'danger'.
    """
    rendered = []
    for key, value, tone in rows:
        tone_class = f" {tone}" if tone else ""
        rendered.append(
            f'<div class="hv-kv-row">'
            f'<span class="hv-kv-key">{esc(key)}</span>'
            f'<span class="hv-kv-val{tone_class}">{esc(value)}</span>'
            f"</div>"
        )
    return "".join(rendered)


def panel(title: str, body_html: str) -> str:
    """Wrap arbitrary HTML in a premium panel with a small title."""
    return f"""
    <div class="hv-panel">
        <div class="hv-panel-title">{esc(title)}</div>
        {body_html}
    </div>
    """


def module_list(
    modules: Iterable[Mapping[str, str]],
    badge: str = "Planned",
    *,
    start_index: int = 1,
    status_map: Mapping[str, str] | None = None,
) -> str:
    """Render product modules as a numbered roadmap/status list."""
    items = []
    for index, module in enumerate(modules, start=start_index):
        item_badge = status_map.get(module.get("key", ""), badge) if status_map else badge
        items.append(
            f"""
            <div class="hv-module">
                <div class="hv-module-num">{index:02d}</div>
                <div>
                    <div class="hv-module-name">{esc(module.get("name", ""))}</div>
                    <div class="hv-module-summary">{esc(module.get("summary", ""))}</div>
                </div>
                <div class="hv-module-badge">{esc(item_badge)}</div>
            </div>
            """
        )
    return '<div class="hv-module-list">' + "".join(items) + "</div>"


def sidebar_brand() -> str:
    return f"""
    <div class="hv-brand">
        <div class="hv-monogram">HV</div>
        <div>
            <div class="hv-brand-name">{esc(config.APP_NAME)}</div>
            <div class="hv-brand-sub">Museum Intelligence</div>
        </div>
    </div>
    """


def sidebar_navigation(active_key: str = "dashboard") -> str:
    """Render the navigation list. Only Dashboard is active in this build."""
    items = []
    for index, module in enumerate(config.PLANNED_MODULES, start=1):
        is_active = module["key"] == active_key
        row_class = "hv-nav-item hv-nav-active" if is_active else "hv-nav-item"
        badge = (
            '<span class="hv-soon" style="color:#7fb98a;border-color:rgba(127,185,138,0.4)">Live</span>'
            if is_active
            else '<span class="hv-soon">Soon</span>'
        )
        items.append(
            f'<div class="{row_class}">'
            f'<span class="hv-nav-num">{index:02d}</span>'
            f'<span class="hv-nav-name">{esc(module["name"])}</span>'
            f"{badge}</div>"
        )
    return (
        '<div class="hv-side-label">Platform</div>'
        '<div class="hv-nav">' + "".join(items) + "</div>"
    )


def sidebar_status(database_ok: bool, gemini_ok: bool, db_size_kb: float = 0.0) -> str:
    db_dot = "hv-dot-ok" if database_ok else "hv-dot-off"
    ai_dot = "hv-dot-ok" if gemini_ok else "hv-dot-off"
    db_text = f"{db_size_kb:,.1f} KB" if database_ok else "Not initialized"
    ai_text = "Key configured" if gemini_ok else "Key not set"
    return f"""
    <div class="hv-side-panel">
        <div class="hv-side-row"><span><span class="hv-dot {db_dot}"></span>Database</span><strong>{esc(db_text)}</strong></div>
        <div class="hv-side-row"><span><span class="hv-dot {ai_dot}"></span>Gemini</span><strong>{esc(ai_text)}</strong></div>
        <div style="margin-top:0.55rem;border-top:1px solid rgba(255,255,255,0.06);padding-top:0.5rem;font-size:0.62rem;">
            {esc(config.APP_NAME)} v{esc(config.APP_VERSION)} · Foundation build
        </div>
    </div>
    """


def note(body_html: str) -> str:
    return f'<div class="hv-note">{body_html}</div>'


def footer() -> str:
    return f"""
    <div class="hv-footer">
        <span>{esc(config.APP_NAME)} · Heritage preservation & museum intelligence</span>
        <span>Foundation build · {esc(config.APP_VERSION)}</span>
    </div>
    """


