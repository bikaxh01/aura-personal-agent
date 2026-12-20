from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app, create_app


def test_health_check() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_app_uses_injected_settings() -> None:
    settings = Settings(
        _env_file=None,
        app_name="Test API",
        app_version="9.9.9",
        cors_origins=["https://example.com"],
    )
    test_app = create_app(settings)

    with TestClient(test_app) as client:
        response = client.get(
            "/health", headers={"Origin": "https://example.com"}
        )

    assert test_app.title == "Test API"
    assert test_app.version == "9.9.9"
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://example.com"
