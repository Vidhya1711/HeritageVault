"""Gemini configuration tests for local .env and GitHub/Streamlit secrets.

These tests never use the real API key and never make a network request. They
verify that the working local configuration path is unchanged and that a
GitHub/Streamlit Cloud deployment can detect securely configured secrets.
"""

from __future__ import annotations

import pytest

import config
import database
import seed_data
from heritagevault.services import assistant

SETTING_NAMES = (
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "GEMINI_TEMPERATURE",
    "GEMINI_MAX_OUTPUT_TOKENS",
    "AI_CONTEXT_ROW_LIMIT",
    "ENABLE_LIVE_GEMINI",
)


@pytest.fixture()
def seeded_db(tmp_path):
    """Create a fresh seeded database without touching the runtime database."""
    path = tmp_path / "gemini_config_test.db"
    database.init_database(path)
    seed_data.seed_database(path)
    return path


def _save_settings() -> dict[str, object]:
    return {name: getattr(config, name) for name in SETTING_NAMES}


def _restore_settings(settings: dict[str, object], secret_provider) -> None:
    config._streamlit_secret = secret_provider
    for name, value in settings.items():
        setattr(config, name, value)


def test_setting_prefers_environment_over_streamlit_secret(monkeypatch):
    monkeypatch.setenv("HV_TEST_PRIORITY", "from-env")
    monkeypatch.setattr(config, "_streamlit_secret", lambda name: "from-secret")

    assert config._setting("HV_TEST_PRIORITY") == "from-env"


def test_setting_uses_streamlit_secret_when_environment_is_empty(monkeypatch):
    monkeypatch.delenv("HV_TEST_SECRET_ONLY", raising=False)
    monkeypatch.setattr(
        config,
        "_streamlit_secret",
        lambda name: "from-secret" if name == "HV_TEST_SECRET_ONLY" else None,
    )

    assert config._setting("HV_TEST_SECRET_ONLY") == "from-secret"


def test_streamlit_secret_key_and_live_flag_are_detected(monkeypatch):
    original_settings = _save_settings()
    original_provider = config._streamlit_secret
    secret_key = "test-key-" + "s" * 30
    secret_values = {
        "GEMINI_API_KEY": secret_key,
        "GEMINI_MODEL": "gemini-3.5-flash-lite",
        "ENABLE_LIVE_GEMINI": "true",
    }

    try:
        for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "ENABLE_LIVE_GEMINI"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(
            config, "_streamlit_secret", lambda name: secret_values.get(name)
        )

        config._load_gemini_settings()

        assert config.GEMINI_API_KEY == secret_key
        assert config.GEMINI_MODEL == "gemini-3.5-flash-lite"
        assert config.ENABLE_LIVE_GEMINI is True
        assert config.gemini_is_configured() is True
    finally:
        _restore_settings(original_settings, original_provider)


def test_placeholder_secret_is_not_treated_as_configured(monkeypatch):
    original_settings = _save_settings()
    original_provider = config._streamlit_secret

    try:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.setattr(
            config,
            "_streamlit_secret",
            lambda name: "your-key-here" if name == "GEMINI_API_KEY" else None,
        )

        config._load_gemini_settings()

        assert config.gemini_is_configured() is False
    finally:
        _restore_settings(original_settings, original_provider)


def test_grounded_answer_uses_client_created_from_streamlit_secret(
    seeded_db, monkeypatch
):
    genai = pytest.importorskip("google.genai")
    original_settings = _save_settings()
    original_provider = config._streamlit_secret
    secret_key = "test-key-" + "g" * 30
    secret_values = {
        "GEMINI_API_KEY": secret_key,
        "GEMINI_MODEL": "gemini-3.5-flash-lite",
        "ENABLE_LIVE_GEMINI": "true",
    }

    class FakeResponse:
        text = "HV-0003 needs review. [artifact:3]"

    class FakeModels:
        def __init__(self):
            self.calls = []

        def generate_content(self, *, model, contents, config):  # noqa: A002
            self.calls.append({"model": model, "contents": contents, "config": config})
            return FakeResponse()

    class FakeClient:
        def __init__(self):
            self.models = FakeModels()

    created: list[str] = []
    client = FakeClient()

    def factory(*, api_key):
        created.append(api_key)
        return client

    try:
        for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "ENABLE_LIVE_GEMINI"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(
            config, "_streamlit_secret", lambda name: secret_values.get(name)
        )
        config._load_gemini_settings()
        monkeypatch.setattr(genai, "Client", factory)

        response = assistant.answer_question(
            "Tell me about HV-0003",
            db_path=seeded_db,
            as_of="2026-06-30",
        )

        assert response.status == "ok"
        assert response.fallback is False
        assert response.model == "gemini-3.5-flash-lite"
        assert [citation.record_id for citation in response.citations] == [3]
        assert created == [secret_key]
        assert len(client.models.calls) == 1
        assert "<records>" in client.models.calls[0]["contents"]
    finally:
        _restore_settings(original_settings, original_provider)


def test_missing_secret_keeps_deterministic_fallback(seeded_db, monkeypatch):
    original_settings = _save_settings()
    original_provider = config._streamlit_secret

    try:
        for name in ("GEMINI_API_KEY", "ENABLE_LIVE_GEMINI"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setattr(
            config,
            "_streamlit_secret",
            lambda name: "true" if name == "ENABLE_LIVE_GEMINI" else None,
        )
        config._load_gemini_settings()

        response = assistant.answer_question(
            "Tell me about HV-0003",
            db_path=seeded_db,
            as_of="2026-06-30",
        )

        assert response.status == "unavailable"
        assert response.fallback is True
        assert "no Gemini API key is configured" in response.error
    finally:
        _restore_settings(original_settings, original_provider)
