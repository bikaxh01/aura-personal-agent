import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.main import create_app


def test_health_check(tmp_path) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'health.db'}"
    )
    test_app = create_app(
        Settings(_env_file=None, log_dir=tmp_path / "logs"),
        db_engine=engine,
    )

    with TestClient(test_app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_app_uses_injected_settings(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        app_name="Test API",
        app_version="9.9.9",
        cors_origins=["https://example.com"],
        log_dir=tmp_path / "logs",
    )
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'cors.db'}"
    )
    test_app = create_app(settings, db_engine=engine)

    with TestClient(test_app) as client:
        response = client.get(
            "/health", headers={"Origin": "https://example.com"}
        )

    assert test_app.title == "Test API"
    assert test_app.version == "9.9.9"
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://example.com"


def test_startup_fails_when_database_is_unreachable(tmp_path) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'missing' / 'unreachable.db'}"
    )
    test_app = create_app(
        Settings(_env_file=None, log_dir=tmp_path / "logs"),
        db_engine=engine,
    )

    with pytest.raises(OperationalError):
        with TestClient(test_app):
            pass
