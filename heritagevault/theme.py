"""Premium museum-inspired visual theme for HeritageVault.

The palette combines deep navy, antique gold and warm beige. The CSS is
injected once per Streamlit run via :func:`apply_theme`.
"""

from __future__ import annotations

import streamlit as st

COLORS = {
    "navy": "#081321",
    "navy_deep": "#050d18",
    "navy_panel": "#0e1e31",
    "navy_soft": "#12263c",
    "gold": "#c9a24a",
    "gold_bright": "#e4c87d",
    "beige": "#f2e8d8",
    "text": "#e9e2d4",
    "muted": "#9cafc4",
    "success": "#7fb98a",
    "warning": "#e0a95e",
    "danger": "#d98a7d",
    "border": "rgba(201, 162, 74, 0.22)",
}

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Inter:wght@300;400;500;600;700&display=swap');

:root {
    --hv-navy: #081321;
    --hv-navy-deep: #050d18;
    --hv-panel: #0e1e31;
    --hv-gold: #c9a24a;
    --hv-gold-bright: #e4c87d;
    --hv-beige: #f2e8d8;
    --hv-text: #e9e2d4;
    --hv-muted: #9cafc4;
    --hv-border: rgba(201, 162, 74, 0.22);
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Segoe UI', sans-serif;
}

.stApp {
    background:
        radial-gradient(1200px 600px at 82% -10%, rgba(201, 162, 74, 0.10), transparent 60%),
        radial-gradient(900px 500px at -10% 110%, rgba(38, 78, 120, 0.22), transparent 65%),
        linear-gradient(160deg, #081321 0%, #07101d 55%, #050d18 100%);
    color: var(--hv-text);
}

header[data-testid="stHeader"] {
    background: transparent;
}
[data-testid="stToolbar"] { right: 1rem; }
#MainMenu, footer { visibility: hidden; }

.block-container {
    padding-top: 2.2rem;
    padding-bottom: 3rem;
    max-width: 1360px;
}

/* ------------------------------ Sidebar ------------------------------ */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0a1828 0%, #071120 100%);
    border-right: 1px solid var(--hv-border);
}
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }
[data-testid="stSidebar"] * { color: var(--hv-text); }

.hv-brand {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    padding: 0.2rem 0.2rem 1.1rem 0.2rem;
    border-bottom: 1px solid var(--hv-border);
    margin-bottom: 1.1rem;
}
.hv-monogram {
    width: 46px;
    height: 46px;
    flex: 0 0 46px;
    border: 1px solid rgba(201, 162, 74, 0.65);
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(145deg, rgba(201,162,74,0.16), rgba(201,162,74,0.03));
    color: var(--hv-gold-bright);
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.35rem;
    font-weight: 700;
    letter-spacing: 0.06em;
}
.hv-brand-name {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.5rem;
    font-weight: 600;
    line-height: 1.1;
    color: var(--hv-beige);
}
.hv-brand-sub {
    font-size: 0.66rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--hv-muted);
    margin-top: 0.2rem;
}

.hv-side-label {
    font-size: 0.64rem;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--hv-muted);
    margin: 1.1rem 0 0.55rem 0.25rem;
}
.hv-nav { display: flex; flex-direction: column; gap: 0.2rem; }
.hv-nav-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.48rem 0.6rem;
    border-radius: 8px;
    font-size: 0.83rem;
    color: #c6cfda;
    border: 1px solid transparent;
}
.hv-nav-item .hv-nav-num {
    font-size: 0.63rem;
    color: rgba(201, 162, 74, 0.7);
    width: 1.1rem;
    flex: 0 0 1.1rem;
    letter-spacing: 0.08em;
}
.hv-nav-item .hv-nav-name { flex: 1; }
.hv-nav-active {
    background: linear-gradient(90deg, rgba(201,162,74,0.16), rgba(201,162,74,0.03));
    border: 1px solid rgba(201, 162, 74, 0.35);
    color: var(--hv-beige);
}
.hv-soon {
    font-size: 0.55rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: rgba(201, 162, 74, 0.8);
    border: 1px solid rgba(201, 162, 74, 0.28);
    border-radius: 999px;
    padding: 0.1rem 0.34rem;
    white-space: nowrap;
}

.hv-side-panel {
    border: 1px solid var(--hv-border);
    background: rgba(255, 255, 255, 0.02);
    border-radius: 10px;
    padding: 0.75rem 0.8rem;
    margin-top: 1.2rem;
    font-size: 0.72rem;
    color: var(--hv-muted);
    line-height: 1.7;
}
.hv-side-panel strong { color: var(--hv-beige); font-weight: 500; }
.hv-side-row { display: flex; justify-content: space-between; gap: 0.5rem; }
.hv-dot {
    display: inline-block;
    width: 6px; height: 6px;
    border-radius: 50%;
    margin-right: 0.35rem;
    vertical-align: middle;
}
.hv-dot-ok { background: #7fb98a; box-shadow: 0 0 6px rgba(127,185,138,0.7); }
.hv-dot-off { background: #d98a7d; box-shadow: 0 0 6px rgba(217,138,125,0.5); }

/* ------------------------------ Hero ------------------------------ */
.hv-hero { padding: 0.4rem 0 0.4rem 0; }
.hv-eyebrow {
    font-size: 0.68rem;
    letter-spacing: 0.26em;
    text-transform: uppercase;
    color: var(--hv-gold);
    margin-bottom: 0.7rem;
}
.hv-title {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: clamp(2.4rem, 4.4vw, 3.7rem);
    font-weight: 600;
    line-height: 1.04;
    color: var(--hv-beige);
    margin: 0;
    letter-spacing: -0.01em;
}
.hv-title span { color: var(--hv-gold-bright); font-style: italic; }
.hv-subtitle {
    font-size: 0.95rem;
    color: var(--hv-muted);
    max-width: 760px;
    line-height: 1.65;
    margin-top: 0.8rem;
    font-weight: 300;
}
.hv-rule {
    width: 92px;
    height: 2px;
    margin: 1.15rem 0 1.3rem 0;
    background: linear-gradient(90deg, var(--hv-gold), rgba(201,162,74,0.05));
}
.hv-chip-row { display: flex; flex-wrap: wrap; gap: 0.45rem; margin-bottom: 0.6rem; }
.hv-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.64rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    padding: 0.28rem 0.6rem;
    border-radius: 999px;
    border: 1px solid var(--hv-border);
    color: var(--hv-muted);
    background: rgba(255,255,255,0.02);
}
.hv-chip-gold { color: var(--hv-gold-bright); border-color: rgba(201,162,74,0.45); }
.hv-chip-ok { color: #a9d6b1; border-color: rgba(127,185,138,0.4); }
.hv-chip-danger { color: #eab4aa; border-color: rgba(217,138,125,0.4); }

/* ------------------------------ Metric cards ------------------------------ */
.hv-metric-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
    gap: 0.75rem;
    margin: 0.4rem 0 1.5rem 0;
}
.hv-metric {
    position: relative;
    border: 1px solid var(--hv-border);
    background: linear-gradient(160deg, rgba(255,255,255,0.045), rgba(255,255,255,0.008));
    border-radius: 12px;
    padding: 0.95rem 1rem 0.85rem 1rem;
    overflow: hidden;
}
.hv-metric::before {
    content: "";
    position: absolute;
    top: 0; left: 0;
    width: 100%; height: 2px;
    background: linear-gradient(90deg, rgba(201,162,74,0.85), rgba(201,162,74,0));
}
.hv-metric-label {
    font-size: 0.64rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--hv-muted);
    margin-bottom: 0.45rem;
}
.hv-metric-value {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 2rem;
    font-weight: 600;
    line-height: 1;
    color: var(--hv-beige);
}
.hv-metric-hint { font-size: 0.67rem; color: var(--hv-muted); margin-top: 0.45rem; }
.hv-metric-warn .hv-metric-value { color: #e8c08a; }
.hv-metric-danger .hv-metric-value { color: #eab4aa; }

/* ------------------------------ Panels ------------------------------ */
.hv-section { margin: 1.6rem 0 0.7rem 0; }
.hv-section-eyebrow {
    font-size: 0.63rem;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--hv-gold);
    margin-bottom: 0.3rem;
}
.hv-section-title {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.55rem;
    font-weight: 600;
    color: var(--hv-beige);
    line-height: 1.2;
}
.hv-section-caption { font-size: 0.78rem; color: var(--hv-muted); margin-top: 0.2rem; }

.hv-panel {
    border: 1px solid var(--hv-border);
    background: linear-gradient(165deg, rgba(14,30,49,0.92), rgba(8,19,33,0.72));
    border-radius: 14px;
    padding: 1.1rem 1.2rem;
    height: 100%;
}
.hv-panel-title {
    font-size: 0.66rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--hv-gold);
    margin-bottom: 0.75rem;
}
.hv-kv-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.4rem 0;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    font-size: 0.79rem;
}
.hv-kv-row:last-child { border-bottom: none; }
.hv-kv-key { color: var(--hv-muted); font-weight: 300; }
.hv-kv-val { color: var(--hv-beige); font-weight: 500; text-align: right; }
.hv-kv-val.gold { color: var(--hv-gold-bright); }
.hv-kv-val.ok { color: #a9d6b1; }
.hv-kv-val.danger { color: #eab4aa; }

.hv-module-list { display: flex; flex-direction: column; gap: 0.4rem; }
.hv-module {
    display: flex;
    align-items: flex-start;
    gap: 0.8rem;
    padding: 0.6rem 0.7rem;
    border: 1px solid rgba(255,255,255,0.055);
    border-radius: 9px;
    background: rgba(255,255,255,0.015);
}
.hv-module-num {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.05rem;
    color: rgba(201,162,74,0.75);
    min-width: 1.4rem;
    line-height: 1.35;
}
.hv-module-name { font-size: 0.82rem; font-weight: 500; color: var(--hv-beige); }
.hv-module-summary { font-size: 0.7rem; color: var(--hv-muted); margin-top: 0.12rem; line-height: 1.45; }
.hv-module-badge {
    margin-left: auto;
    font-size: 0.55rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: rgba(201,162,74,0.85);
    border: 1px solid rgba(201,162,74,0.3);
    border-radius: 999px;
    padding: 0.13rem 0.4rem;
    white-space: nowrap;
}

.hv-note {
    border-left: 2px solid var(--hv-gold);
    background: rgba(201,162,74,0.05);
    padding: 0.7rem 0.9rem;
    font-size: 0.75rem;
    color: var(--hv-muted);
    border-radius: 0 8px 8px 0;
    line-height: 1.6;
}
.hv-note strong { color: var(--hv-beige); font-weight: 500; }

.hv-footer {
    margin-top: 2.2rem;
    padding-top: 1rem;
    border-top: 1px solid var(--hv-border);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
    font-size: 0.65rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: rgba(156,175,196,0.65);
}

/* ------------------------------ Streamlit widgets ------------------------------ */
[data-testid="stSidebar"] .stButton {
    margin-bottom: -0.35rem;
}
[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    justify-content: flex-start;
    text-align: left;
    padding: 0.5rem 0.72rem;
    border-radius: 8px;
    font-size: 0.83rem;
    font-weight: 500;
    letter-spacing: 0.01em;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
[data-testid="stSidebar"] .stButton > button[kind="secondary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    background: rgba(255, 255, 255, 0.015);
    color: #c6cfda;
    border: 1px solid transparent;
    box-shadow: none;
}
[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover,
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
    background: rgba(201, 162, 74, 0.09);
    border-color: rgba(201, 162, 74, 0.28);
    color: var(--hv-beige);
    transform: none;
    box-shadow: none;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
    background: linear-gradient(90deg, rgba(201,162,74,0.22), rgba(201,162,74,0.06));
    border: 1px solid rgba(201, 162, 74, 0.5);
    color: var(--hv-beige);
    font-weight: 600;
    box-shadow: none;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover,
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:hover {
    background: linear-gradient(90deg, rgba(201,162,74,0.28), rgba(201,162,74,0.1));
    border-color: rgba(228, 200, 125, 0.7);
    color: var(--hv-beige);
    transform: none;
    box-shadow: none;
}

.stButton > button {
    background: linear-gradient(180deg, #d3ad57, #b28c35);
    color: #0a1524;
    border: 1px solid rgba(228,200,125,0.7);
    border-radius: 8px;
    font-weight: 600;
    letter-spacing: 0.03em;
    padding: 0.45rem 1.1rem;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(201,162,74,0.22);
    background: linear-gradient(180deg, #e2bf6c, #c09a3f);
    color: #081321;
}
.stButton > button:focus { box-shadow: 0 0 0 2px rgba(201,162,74,0.35); }

[data-testid="stAlert"] {
    background: rgba(14,30,49,0.85);
    border: 1px solid var(--hv-border);
    border-radius: 10px;
    color: var(--hv-text);
}
[data-testid="stSpinner"] { color: var(--hv-gold); }

/* Plotly transparent background */
.js-plotly-plot .plotly .main-svg { background: transparent !important; }
.js-plotly-plot .plotly .modebar { display: none !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: #071120; }
::-webkit-scrollbar-thumb { background: rgba(201,162,74,0.25); border-radius: 8px; }
::-webkit-scrollbar-thumb:hover { background: rgba(201,162,74,0.4); }

@media (max-width: 880px) {
    .block-container { padding-top: 1.2rem; }
    .hv-title { font-size: 2.25rem; }
    .hv-metric-value { font-size: 1.7rem; }
}
</style>
"""


def apply_theme() -> None:
    """Inject the HeritageVault stylesheet into the current Streamlit page."""
    st.markdown(_CSS, unsafe_allow_html=True)
