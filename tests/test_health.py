import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import app


def test_health_returns_ok() -> None:
    """GET /health returns 200 and status ok without touching a database."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_default_timezone() -> None:
    """Settings defaults to Asia/Dhaka and exposes a ZoneInfo object."""
    settings = Settings(_env_file=None)
    assert settings.timezone == "Asia/Dhaka"
    assert str(settings.tz) == "Asia/Dhaka"


def test_settings_rejects_invalid_timezone() -> None:
    """Settings rejects unknown IANA timezone strings."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, timezone="Invalid/Zone")


def test_settings_empty_group_chat_id_defaults_to_zero() -> None:
    """An empty GROUP_CHAT_ID string (as in .env.example) parses as 0."""
    settings = Settings(_env_file=None, group_chat_id="")
    assert settings.group_chat_id == 0
