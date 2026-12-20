import pytest

from app.core.config import BASE_DIR, DEFAULT_LLM_BASE_URL, Settings

SETTINGS_ENV_VARS = (
    "APP_NAME",
    "APP_VERSION",
    "ENVIRONMENT",
    "DEBUG",
    "API_V1_PREFIX",
    "HOST",
    "PORT",
    "LOG_LEVEL",
    "LOG_DIR",
    "CORS_ORIGINS",
    "DATABASE_URL",
    "DATABSE_URL",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "OPENAI_API_KEY",
)


@pytest.fixture(autouse=True)
def clear_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SETTINGS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def test_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "Aura Personal Agent API"
    assert settings.app_version == "0.1.0"
    assert settings.environment == "development"
    assert settings.debug is False
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.host == "0.0.0.0"
    assert settings.port == 8000
    assert settings.log_level == "INFO"
    assert settings.log_dir == BASE_DIR / "logs"
    assert settings.cors_origins == [
        "http://localhost:3000",
        "http://localhost:5173",
    ]
    assert settings.database_url == "sqlite+aiosqlite:///./aura.db"
    assert settings.llm_base_url == DEFAULT_LLM_BASE_URL
    assert settings.llm_api_key is None


def test_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_NAME", "Test API")
    monkeypatch.setenv("ENVIRONMENT", "TESTING")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("PORT", "9000")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv(
        "CORS_ORIGINS", "https://example.com, https://app.example.com"
    )
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test.db")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.com/v1/")
    monkeypatch.setenv("LLM_API_KEY", "sk-test-secret")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Test API"
    assert settings.environment == "testing"
    assert settings.debug is True
    assert settings.port == 9000
    assert settings.log_level == "DEBUG"
    assert settings.cors_origins == [
        "https://example.com",
        "https://app.example.com",
    ]
    assert settings.database_url == "sqlite:///./test.db"
    assert settings.llm_base_url == "https://llm.example.com/v1/"
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "sk-test-secret"
    assert "sk-test-secret" not in repr(settings)


def test_reads_values_from_dotenv(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                'APP_NAME="Dotenv API"',
                "PORT=9001",
                'CORS_ORIGINS=["https://example.com"]',
                'LLM_BASE_URL="https://llm.example.com/v1/"',
                'LLM_API_KEY="sk-dotenv-secret"',
            ]
        ),
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "Dotenv API"
    assert settings.port == 9001
    assert settings.cors_origins == ["https://example.com"]
    assert settings.llm_base_url == "https://llm.example.com/v1/"
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "sk-dotenv-secret"


def test_blank_values_and_cors_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "   ")
    monkeypatch.setenv(
        "CORS_ORIGINS", '["https://example.com", "https://app.example.com"]'
    )

    settings = Settings(_env_file=None)

    assert settings.llm_api_key is None
    assert settings.cors_origins == [
        "https://example.com",
        "https://app.example.com",
    ]


def test_database_url_accepts_existing_env_spelling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABSE_URL", "postgresql://user:pass@localhost:5432/aura"
    )

    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql://user:pass@localhost:5432/aura"


def test_database_url_prefers_correct_spelling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./correct.db")
    monkeypatch.setenv("DATABSE_URL", "sqlite:///./typo.db")

    settings = Settings(_env_file=None)

    assert settings.database_url == "sqlite:///./correct.db"


def test_openai_api_key_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-old-key")

    settings = Settings(_env_file=None)

    assert settings.llm_api_key is None


def test_rejects_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "70000")

    with pytest.raises(ValueError):
        Settings(_env_file=None)
