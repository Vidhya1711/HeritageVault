"""Phase 1 UI navigation and application-shell tests for HeritageVault.

Exercises the unified sidebar navigation, stable internal module keys,
conditional module routing, accurate module status states, and absence of
duplicate navigation menus via ``streamlit.testing.v1.AppTest`` against
isolated temporary databases.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import config
import database
import seed_data

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"

EXPECTED_MODULE_KEYS = (
    "dashboard",
    "catalog",
    "heritage_guard",
    "conservation",
    "exhibitions",
    "visitors",
    "restoration",
    "assistant",
)


@pytest.fixture()
def db_path(tmp_path):
    """Create a fresh, seeded SQLite database per test."""
    path = tmp_path / "nav_test.db"
    database.init_database(path)
    seed_data.seed_database(path)
    return path


def _launch_app(monkeypatch, db_path, *, active_module: str | None = None):
    """Run app.py against an isolated database with Gemini disabled."""
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    app = AppTest.from_file(APP_PATH, default_timeout=60)
    if active_module is not None:
        app.session_state["active_module"] = active_module
    app.run()
    return app


def _markdown_text(app) -> str:
    return "\n".join(str(node.value) for node in app.markdown)


def _info_text(app) -> str:
    return "\n".join(str(node.value) for node in app.info)


def test_planned_modules_define_eight_stable_keys():
    assert config.MODULE_KEYS == EXPECTED_MODULE_KEYS
    assert len(config.PLANNED_MODULES) == 8
    assert config.get_module_meta("conservation")["name"] == "Conservation Management"
    assert config.get_module_meta("unknown") is None


def test_single_unified_sidebar_navigation_on_initial_load(monkeypatch, db_path):
    app = _launch_app(monkeypatch, db_path)

    assert not app.exception
    assert app.session_state["active_module"] == "dashboard"

    nav_buttons = [
        btn for btn in app.button if btn.key and btn.key.startswith("nav_")
    ]
    assert [btn.key for btn in nav_buttons] == [
        f"nav_{key}" for key in EXPECTED_MODULE_KEYS
    ]

    # Active button uses primary styling; inactive buttons use secondary.
    active_btn = next(btn for btn in nav_buttons if btn.key == "nav_dashboard")
    assert active_btn.proto.type == "primary"
    for btn in nav_buttons:
        if btn.key != "nav_dashboard":
            assert btn.proto.type == "secondary"

    # No legacy duplicate selectbox or static HTML sidebar menu.
    assert not any(sb.key == "er_module_selector" for sb in app.selectbox)
    dashboard_md = _markdown_text(app)
    assert '<div class="hv-nav-item' not in dashboard_md
    assert "Conservation Management" in dashboard_md
    assert "Not Yet Available" not in dashboard_md


@pytest.mark.parametrize("target_key", EXPECTED_MODULE_KEYS)
def test_sidebar_navigation_switches_to_every_module_without_crash(
    monkeypatch, db_path, target_key
):
    app = _launch_app(monkeypatch, db_path)
    assert not app.exception

    nav_btn = next(btn for btn in app.button if btn.key == f"nav_{target_key}")
    nav_btn.click().run()

    assert not app.exception
    assert app.session_state["active_module"] == target_key
    active_btn = next(btn for btn in app.button if btn.key == f"nav_{target_key}")
    assert active_btn.proto.type == "primary"


def test_conservation_module_renders_real_content(monkeypatch, db_path):
    app = _launch_app(monkeypatch, db_path)
    next(btn for btn in app.button if btn.key == "nav_conservation").click().run()

    assert not app.exception
    rendered = _markdown_text(app)
    info = _info_text(app)
    assert "Conservation Management" in rendered
    assert "Treatment planning and conservation workload" in rendered
    assert "Not Yet Available" not in info
    assert "Collection at a glance" not in rendered
    assert "Artifact Results" not in rendered


def test_implemented_module_routes_are_isolated(monkeypatch, db_path):
    app = _launch_app(monkeypatch, db_path)

    # Smart Artifact Catalog route
    next(btn for btn in app.button if btn.key == "nav_catalog").click().run()
    assert not app.exception
    catalog_md = _markdown_text(app)
    assert "Smart Artifact Catalog" in catalog_md
    assert "Artifact Results" in catalog_md
    assert "Collection at a glance" not in catalog_md
    assert "Explainable artifact risk" not in catalog_md

    # HeritageGuard route
    next(btn for btn in app.button if btn.key == "nav_heritage_guard").click().run()
    assert not app.exception
    hg_md = _markdown_text(app)
    assert "Explainable artifact risk" in hg_md
    assert "Collection at a glance" not in hg_md
    assert "Artifact Results" not in hg_md

    # AI Heritage Assistant route
    next(btn for btn in app.button if btn.key == "nav_assistant").click().run()
    assert not app.exception
    ai_md = _markdown_text(app)
    assert "Ask the collection" in ai_md
    assert "Collection at a glance" not in ai_md
    assert "Artifact Results" not in ai_md

    # Return to Dashboard route
    next(btn for btn in app.button if btn.key == "nav_dashboard").click().run()
    assert not app.exception
    dash_md = _markdown_text(app)
    assert "Collection at a glance" in dash_md


@pytest.mark.parametrize(
    ("module_key", "expected_heading"),
    (
        ("exhibitions", "Exhibition Readiness"),
        ("visitors", "Visitor Intelligence"),
        ("restoration", "Digital Restoration Timeline"),
    ),
)
def test_implemented_module_routes_render_real_content(
    monkeypatch, db_path, module_key, expected_heading
):
    app = _launch_app(monkeypatch, db_path)
    next(btn for btn in app.button if btn.key == f"nav_{module_key}").click().run()

    assert not app.exception
    rendered = _markdown_text(app)
    headings = "\n".join(str(node.value) for node in app.title)
    headings += "\n" + "\n".join(str(node.value) for node in app.subheader)

    assert "Collection at a glance" not in rendered
    assert "Not Yet Available" not in _info_text(app)
    assert expected_heading in rendered or expected_heading in headings


def test_invalid_active_module_resets_to_dashboard(monkeypatch, db_path):
    app = _launch_app(monkeypatch, db_path, active_module="invalid_module_xyz")

    assert not app.exception
    assert app.session_state["active_module"] == "dashboard"
    assert "Collection at a glance" in _markdown_text(app)
