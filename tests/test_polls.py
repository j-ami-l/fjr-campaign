from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_db
from app.main import app
from app.models import Poll, User, Vote
from app.services.polls import handle_poll_answer, post_daily_fajr_poll


def _scalar_result(value: object) -> MagicMock:
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def test_job_fajr_poll_rejects_missing_or_wrong_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /jobs/fajr-poll returns 403 when X-Job-Secret is missing or wrong."""
    monkeypatch.setenv("JOB_SECRET", "job-secret-123")
    get_settings.cache_clear()

    async def fake_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = fake_db
    try:
        client = TestClient(app)
        assert client.post("/jobs/fajr-poll").status_code == 403
        assert (
            client.post(
                "/jobs/fajr-poll", headers={"X-Job-Secret": "wrong"}
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


@pytest.mark.anyio
async def test_post_daily_fajr_poll_reserves_row_then_sends() -> None:
    """post_daily_fajr_poll commits pending row before sending and marks open."""
    events: list[str] = []
    added: list[object] = []

    session = MagicMock()
    session.execute = AsyncMock(return_value=_scalar_result(None))

    def fake_add(obj: object) -> None:
        if isinstance(obj, Poll):
            obj.id = 10
        added.append(obj)

    session.add = MagicMock(side_effect=fake_add)

    async def fake_commit() -> None:
        events.append("commit")

    session.commit = AsyncMock(side_effect=fake_commit)
    session.rollback = AsyncMock()

    async def fake_send_poll(**kwargs: object) -> SimpleNamespace:
        events.append("send_poll")
        assert kwargs["message_thread_id"] == 42
        assert kwargs["is_anonymous"] is False
        assert kwargs["allows_multiple_answers"] is False
        assert kwargs["open_period"] == 7200
        return SimpleNamespace(
            message_id=555,
            poll=SimpleNamespace(id="tg-poll-1"),
        )

    bot = MagicMock()
    bot.send_poll = AsyncMock(side_effect=fake_send_poll)

    now = datetime(2026, 12, 30, 0, 0, tzinfo=timezone.utc)
    result = await post_daily_fajr_poll(
        session,
        bot,
        chat_id=-100123,
        tz=ZoneInfo("Asia/Dhaka"),
        message_thread_id=42,
        now=now,
    )

    assert events == ["commit", "send_poll", "commit"]
    assert result["status"] == "posted"
    assert result["telegram_poll_id"] == "tg-poll-1"
    poll = added[0]
    assert isinstance(poll, Poll)
    assert poll.status == "open"
    assert poll.message_id == 555
    assert poll.opens_at == now
    assert poll.closes_at == now + timedelta(seconds=7200)


@pytest.mark.anyio
async def test_post_daily_fajr_poll_skips_if_already_open() -> None:
    """Calling post_daily_fajr_poll when today's poll is open skips sending."""
    existing = Poll(
        id=7,
        chat_id=-100123,
        prayer_date=date(2026, 12, 30),
        status="open",
    )
    session = MagicMock()
    session.execute = AsyncMock(return_value=_scalar_result(existing))
    session.commit = AsyncMock()

    bot = MagicMock()
    bot.send_poll = AsyncMock()

    result = await post_daily_fajr_poll(
        session,
        bot,
        chat_id=-100123,
        tz=ZoneInfo("Asia/Dhaka"),
    )

    assert result["status"] == "skipped"
    bot.send_poll.assert_not_awaited()


@pytest.mark.anyio
async def test_post_daily_fajr_poll_retries_failed_and_marks_failed_on_error() -> None:
    """A failed poll is retried; send errors mark the poll failed again."""
    existing = Poll(
        id=8,
        chat_id=-100123,
        prayer_date=date(2026, 12, 30),
        status="failed",
    )
    session = MagicMock()
    session.execute = AsyncMock(return_value=_scalar_result(existing))
    session.commit = AsyncMock()

    bot = MagicMock()
    bot.send_poll = AsyncMock(side_effect=RuntimeError("Telegram error"))

    with pytest.raises(RuntimeError, match="Telegram error"):
        await post_daily_fajr_poll(
            session,
            bot,
            chat_id=-100123,
            tz=ZoneInfo("Asia/Dhaka"),
        )

    assert existing.status == "failed"
    assert session.commit.await_count == 2


@pytest.mark.anyio
async def test_handle_poll_answer_vote_change_retract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """handle_poll_answer records, updates, and retracts votes."""
    now = datetime(2026, 12, 30, 1, 0, tzinfo=timezone.utc)
    poll = Poll(
        id=1,
        chat_id=-100123,
        prayer_date=date(2026, 12, 30),
        telegram_poll_id="tg-poll-1",
        status="open",
        opens_at=now - timedelta(minutes=10),
        closes_at=now + timedelta(minutes=110),
    )
    user = User(telegram_id=42, first_name="Ali", username="ali")
    monkeypatch.setattr(
        "app.services.polls.upsert_user", AsyncMock(return_value=user)
    )

    tg_user = SimpleNamespace(
        id=42, is_bot=False, first_name="Ali", username="ali"
    )

    # 1. Initial vote "Yes" (option 0)
    session = MagicMock()
    session.execute = AsyncMock(
        side_effect=[_scalar_result(poll), _scalar_result(None)]
    )
    added: list[object] = []
    session.add = MagicMock(side_effect=added.append)
    session.commit = AsyncMock()

    status_yes = await handle_poll_answer(
        session,
        poll_answer=SimpleNamespace(
            poll_id="tg-poll-1", user=tg_user, option_ids=[0]
        ),
        now=now,
    )
    assert status_yes == "recorded"
    assert isinstance(added[0], Vote)
    assert added[0].prayed is True

    # 2. Change vote to "Not today" (option 1)
    existing_vote = added[0]
    session2 = MagicMock()
    session2.execute = AsyncMock(
        side_effect=[_scalar_result(poll), _scalar_result(existing_vote)]
    )
    session2.commit = AsyncMock()

    status_no = await handle_poll_answer(
        session2,
        poll_answer=SimpleNamespace(
            poll_id="tg-poll-1", user=tg_user, option_ids=[1]
        ),
        now=now,
    )
    assert status_no == "recorded"
    assert existing_vote.prayed is False

    # 3. Retract vote (empty option_ids)
    session3 = MagicMock()
    session3.execute = AsyncMock(
        side_effect=[_scalar_result(poll), MagicMock()]
    )
    session3.commit = AsyncMock()

    status_retract = await handle_poll_answer(
        session3,
        poll_answer=SimpleNamespace(
            poll_id="tg-poll-1", user=tg_user, option_ids=[]
        ),
        now=now,
    )
    assert status_retract == "retracted"
    assert session3.execute.await_count == 2


@pytest.mark.anyio
async def test_handle_poll_answer_ignores_unknown_and_late() -> None:
    """Unknown polls and answers received after closes_at are ignored."""
    now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
    tg_user = SimpleNamespace(
        id=42, is_bot=False, first_name="Ali", username="ali"
    )

    # Unknown poll
    session_unknown = MagicMock()
    session_unknown.execute = AsyncMock(return_value=_scalar_result(None))
    res_unknown = await handle_poll_answer(
        session_unknown,
        poll_answer=SimpleNamespace(
            poll_id="missing", user=tg_user, option_ids=[0]
        ),
        now=now,
    )
    assert res_unknown == "unknown_poll"

    # Late answer
    closed_poll = Poll(
        id=2,
        chat_id=-100123,
        prayer_date=date(2026, 12, 30),
        telegram_poll_id="tg-poll-2",
        status="open",
        closes_at=now - timedelta(seconds=1),
    )
    session_late = MagicMock()
    session_late.execute = AsyncMock(return_value=_scalar_result(closed_poll))
    res_late = await handle_poll_answer(
        session_late,
        poll_answer=SimpleNamespace(
            poll_id="tg-poll-2", user=tg_user, option_ids=[0]
        ),
        now=now,
    )
    assert res_late == "late"
