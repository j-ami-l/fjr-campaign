from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_db
from app.main import app
from app.models import Poll
from app.services.stats import (
    LeaderboardEntry,
    build_leaderboard_rows,
    compute_user_stats,
    format_leaderboard_message,
    get_week_bounds,
)


def _poll(
    poll_id: int,
    prayer_date: date,
    *,
    status: str = "open",
    closed: bool = True,
    now: datetime,
) -> Poll:
    closes_at = (
        now - timedelta(hours=1) if closed else now + timedelta(hours=1)
    )
    return Poll(
        id=poll_id,
        chat_id=-100123,
        prayer_date=prayer_date,
        status=status,
        closes_at=closes_at,
    )


def test_compute_user_stats_hand_calculated_streaks_and_days_tracked() -> None:
    """Verify yes_count, days_tracked, current_streak, and longest_streak."""
    tz = ZoneInfo("Asia/Dhaka")
    # Registered on Dec 24 (Asia/Dhaka)
    created_at = datetime(2026, 12, 24, 10, 0, tzinfo=tz).astimezone(
        timezone.utc
    )
    now = datetime(2026, 12, 30, 0, 30, tzinfo=timezone.utc)  # 06:30 Dhaka

    polls = [
        # Before registration, unanswered -> excluded from days_tracked
        _poll(1, date(2026, 12, 23), now=now),
        # Registration day, unanswered -> excluded from days_tracked
        _poll(2, date(2026, 12, 24), now=now),
        # Dec 25: Yes -> streak 1
        _poll(3, date(2026, 12, 25), now=now),
        # Dec 26: Yes -> streak 2
        _poll(4, date(2026, 12, 26), now=now),
        # Dec 27: Failed poll -> ignored completely
        _poll(5, date(2026, 12, 27), status="failed", now=now),
        # Dec 28: No -> breaks streak (longest=2, current=0), still tracked
        _poll(6, date(2026, 12, 28), now=now),
        # Dec 29: Yes -> current=1, longest=2
        _poll(7, date(2026, 12, 29), now=now),
        # Dec 30: Open & unanswered -> does NOT break streak, excluded from days_tracked
        _poll(8, date(2026, 12, 30), closed=False, now=now),
    ]
    votes = {3: True, 4: True, 6: False, 7: True}

    stats = compute_user_stats(
        polls=polls,
        votes_by_poll_id=votes,
        user_created_at=created_at,
        tz=tz,
        now=now,
    )

    assert stats.yes_count == 3
    assert stats.days_tracked == 4  # Dec 25, 26, 28, 29
    assert stats.current_streak == 1
    assert stats.longest_streak == 2


def test_compute_user_stats_includes_registration_day_if_voted() -> None:
    """Registration day's poll counts in days_tracked if the user voted on it."""
    tz = ZoneInfo("Asia/Dhaka")
    created_at = datetime(2026, 12, 30, 0, 10, tzinfo=tz).astimezone(
        timezone.utc
    )
    now = datetime(2026, 12, 30, 1, 0, tzinfo=timezone.utc)

    polls = [_poll(1, date(2026, 12, 30), closed=False, now=now)]
    votes = {1: True}

    stats = compute_user_stats(
        polls=polls,
        votes_by_poll_id=votes,
        user_created_at=created_at,
        tz=tz,
        now=now,
    )

    assert stats.yes_count == 1
    assert stats.days_tracked == 1
    assert stats.current_streak == 1
    assert stats.longest_streak == 1


def test_get_week_bounds_saturday_to_friday() -> None:
    """Week always runs Saturday through Friday."""
    # Wednesday Dec 30, 2026 -> Sat Dec 26 .. Fri Jan 1
    start, end = get_week_bounds(date(2026, 12, 30))
    assert start == date(2026, 12, 26)
    assert end == date(2027, 1, 1)

    # Saturday Dec 26, 2026 -> Sat Dec 26 .. Fri Jan 1
    assert get_week_bounds(date(2026, 12, 26)) == (
        date(2026, 12, 26),
        date(2027, 1, 1),
    )

    # Friday Jan 1, 2027 -> Sat Dec 26 .. Fri Jan 1
    assert get_week_bounds(date(2027, 1, 1)) == (
        date(2026, 12, 26),
        date(2027, 1, 1),
    )


def test_build_leaderboard_rows_standard_ranking_and_zero_filter() -> None:
    """Standard ranking (1, 1, 3) is used and 0-score entries are excluded."""
    entries = [
        LeaderboardEntry(name="Zaid", yes_count=5),
        LeaderboardEntry(name="Ali", yes_count=5),
        LeaderboardEntry(name="Bilal", yes_count=3),
        LeaderboardEntry(name="Omar", yes_count=0),
    ]
    ranked = build_leaderboard_rows(entries)
    assert [(r.rank, r.name, r.yes_count) for r in ranked] == [
        (1, "Ali", 5),
        (1, "Zaid", 5),
        (3, "Bilal", 3),
    ]


def test_format_leaderboard_message_empty() -> None:
    """Empty leaderboard returns a short friendly message."""
    msg = format_leaderboard_message(
        [],
        week_start=date(2026, 12, 26),
        week_end=date(2027, 1, 1),
    )
    assert "no" in msg.lower()


def test_job_weekly_leaderboard_rejects_wrong_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /jobs/weekly-leaderboard returns 403 on missing or wrong secret."""
    monkeypatch.setenv("JOB_SECRET", "job-secret-123")
    get_settings.cache_clear()

    async def fake_db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = fake_db
    try:
        client = TestClient(app)
        assert client.post("/jobs/weekly-leaderboard").status_code == 403
        assert (
            client.post(
                "/jobs/weekly-leaderboard", headers={"X-Job-Secret": "bad"}
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
