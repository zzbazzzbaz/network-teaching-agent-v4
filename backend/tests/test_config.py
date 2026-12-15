from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"


def _seed_env(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {
        "DATABASE_URL": "postgresql+asyncpg://u:p@127.0.0.1:5432/db",
        "CORS_ORIGINS": '["http://localhost:5173"]',
        "JWT_SECRET_KEY": "test-secret",
        "LLM_BASE_URL": "https://api.example.com/v1",
        "LLM_API_KEY": "test-llm-key",
        "LLM_MODEL": "test-model",
        "LLM_VISION_MODEL": "test-vision",
        "OSS_ENDPOINT": "https://oss-cn-beijing.aliyuncs.com",
        "OSS_BUCKET": "test-bucket",
        "OSS_ACCESS_KEY_ID": "test-ak",
        "OSS_ACCESS_KEY_SECRET": "test-sk",
        "LANGFUSE_BASE_URL": "https://jp.cloud.langfuse.com",
        "LANGFUSE_PUBLIC_KEY": "pk-test",
        "LANGFUSE_SECRET_KEY": "sk-test",
    }
    for k, v in values.items():
        monkeypatch.setenv(k, v)


def test_missing_variable_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_env(monkeypatch)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_empty_variable_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_env(monkeypatch)
    monkeypatch.setenv("DATABASE_URL", "   ")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_env_example_matches_settings() -> None:
    keys = {
        line.split("=", 1)[0].strip().lower()
        for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    backend_keys = {key for key in keys if not key.startswith("vite_")}
    assert backend_keys == set(Settings.model_fields)


def test_settings_has_zero_defaults() -> None:
    for name, field in Settings.model_fields.items():
        assert field.is_required(), f"Settings.{name} must not define a default value"
