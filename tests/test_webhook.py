from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.bot import handle_start, is_allowed_chat
from app.config import get_settings
from app.db import get_db
from app.main import app


def test_is_allowed_chat_rules() -> None:
    """Commands work in target group and DMs (unless group_only), never other groups."""
    target = -100123456
    assert is_allowed_chat(target, "supergroup", target) is True
    assert is_allowed_chat(target, "group", target) is True
    assert is_allowed_chat(-100999999, "supergroup", target) is False
    assert is_allowed_chat(42, "private", target) is True
    assert is_allowed_chat(42, "private", target, group_only=True) is False
    assert is_allowed_chat(target, "supergroup", target, group_only=True) is True
    assert is_allowed_chat(target, "supergroup", 0) is False


def test_webhook_rejects_missing_or_wrong_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /telegram/webhook returns 403 when secret header is missing or wrong."""
    monkeypatch.setenv("WEBHOOK_SECRET", "top-secret-token")
    get_settings.cache_clear()

    async def fake_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = fake_db
    try:
        client = TestClient(app)
        resp_missing = client.post("/telegram/webhook", json={"update_id": 1})
        assert resp_missing.status_code == 403

        resp_wrong = client.post(
            "/telegram/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
        )
        assert resp_wrong.status_code == 403
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_webhook_accepts_valid_secret_and_feeds_dispatcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /telegram/webhook feeds Update to Dispatcher when secret matches."""
    monkeypatch.setenv("WEBHOOK_SECRET", "top-secret-token")
    get_settings.cache_clear()

    mock_bot = MagicMock()
    mock_feed = AsyncMock()
    monkeypatch.setattr("app.main.get_bot", lambda: mock_bot)
    monkeypatch.setattr("app.main.dp.feed_update", mock_feed)

    async def fake_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = fake_db
    try:
        client = TestClient(app)
        resp = client.post(
            "/telegram/webhook",
            json={"update_id": 123},
            headers={"X-Telegram-Bot-Api-Secret-Token": "top-secret-token"},
        )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}
        mock_feed.assert_awaited_once()
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


@pytest.mark.anyio
async def test_handle_start_registers_user_and_replies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """/start upserts the user and sends a welcome message in allowed chats."""
    monkeypatch.setenv("GROUP_CHAT_ID", "-100123456")
    get_settings.cache_clear()

    mock_upsert = AsyncMock()
    monkeypatch.setattr("app.bot.upsert_user", mock_upsert)

    message = MagicMock()
    message.chat.id = -100123456
    message.chat.type = "supergroup"
    message.from_user.id = 999
    message.from_user.is_bot = False
    message.from_user.first_name = "Ali"
    message.from_user.username = "ali_dev"
    message.answer = AsyncMock()

    session = AsyncMock()
    try:
        await handle_start(message, session)
        mock_upsert.assert_awaited_once_with(
            session,
            telegram_id=999,
            first_name="Ali",
            username="ali_dev",
        )
        message.answer.assert_awaited_once()
        reply_text = message.answer.call_args.args[0]
        assert "registered" in reply_text.lower()
    finally:
        get_settings.cache_clear()


@pytest.mark.anyio
async def test_handle_start_ignores_other_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """/start is ignored in groups other than GROUP_CHAT_ID."""
    monkeypatch.setenv("GROUP_CHAT_ID", "-100123456")
    get_settings.cache_clear()

    mock_upsert = AsyncMock()
    monkeypatch.setattr("app.bot.upsert_user", mock_upsert)

    message = MagicMock()
    message.chat.id = -100999999
    message.chat.type = "supergroup"
    message.answer = AsyncMock()

    try:
        await handle_start(message, AsyncMock())
        mock_upsert.assert_not_awaited()
        message.answer.assert_not_awaited()
    finally:
        get_settings.cache_clear()
