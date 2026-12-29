from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Poll, User, Vote


@dataclass(frozen=True)
class UserStats:
    """Computed Fajr statistics for a single member."""

    yes_count: int
    days_tracked: int
    current_streak: int
    longest_streak: int


@dataclass(frozen=True)
class LeaderboardEntry:
    """Raw weekly score for a visible member."""

    name: str
    yes_count: int


@dataclass(frozen=True)
class RankedEntry:
    """Ranked weekly leaderboard row."""

    rank: int
    name: str
    yes_count: int


def is_poll_open(poll: Poll, now: datetime) -> bool:
    """Return True if the poll is open and its close time has not passed."""
    return poll.status == "open" and poll.closes_at is not None and now <= poll.closes_at


def get_week_bounds(target_date: date) -> tuple[date, date]:
    """Return (Saturday, Friday) dates for the week containing target_date."""
    days_since_saturday = (target_date.weekday() - 5) % 7
    week_start = target_date - timedelta(days=days_since_saturday)
    week_end = week_start + timedelta(days=6)
    return week_start, week_end


def compute_user_stats(
    *,
    polls: list[Poll],
    votes_by_poll_id: dict[int, bool],
    user_created_at: datetime,
    tz: ZoneInfo,
    now: datetime | None = None,
) -> UserStats:
    """Calculate yes count, days tracked, and streaks from posted polls and votes."""
    current_utc = now or datetime.now(timezone.utc)
    created_date = user_created_at.astimezone(tz).date()

    posted_polls = sorted(
        (p for p in polls if p.status == "open"),
        key=lambda p: p.prayer_date,
    )

    yes_count = 0
    days_tracked = 0
    running_streak = 0
    longest_streak = 0

    for poll in posted_polls:
        voted = poll.id in votes_by_poll_id
        answer = votes_by_poll_id.get(poll.id)

        if answer is True:
            yes_count += 1
            running_streak += 1
            longest_streak = max(longest_streak, running_streak)
        elif answer is None and is_poll_open(poll, current_utc):
            pass
        else:
            running_streak = 0

        if voted:
            days_tracked += 1
        elif poll.prayer_date > created_date and not is_poll_open(poll, current_utc):
            days_tracked += 1

    return UserStats(
        yes_count=yes_count,
        days_tracked=days_tracked,
        current_streak=running_streak,
        longest_streak=longest_streak,
    )


def build_leaderboard_rows(entries: list[LeaderboardEntry]) -> list[RankedEntry]:
    """Filter out zero scores and apply standard competition ranking (1, 1, 3)."""
    positive = [entry for entry in entries if entry.yes_count > 0]
    positive.sort(key=lambda entry: (-entry.yes_count, entry.name.casefold()))

    ranked: list[RankedEntry] = []
    current_rank = 0
    prev_score: int | None = None

    for index, entry in enumerate(positive, start=1):
        if entry.yes_count != prev_score:
            current_rank = index
            prev_score = entry.yes_count
        ranked.append(
            RankedEntry(
                rank=current_rank,
                name=entry.name,
                yes_count=entry.yes_count,
            )
        )
    return ranked


def format_leaderboard_message(
    ranked: list[RankedEntry],
    *,
    week_start: date,
    week_end: date,
) -> str:
    """Format the weekly leaderboard for Telegram."""
    header = (
        f"Fajr Weekly Leaderboard ({week_start.strftime('%b %d')} – "
        f"{week_end.strftime('%b %d')})"
    )
    if not ranked:
        return f"{header}\n\nNo Fajr prayers recorded for this week yet."

    lines = [header, ""]
    for row in ranked:
        unit = "day" if row.yes_count == 1 else "days"
        lines.append(f"{row.rank}. {row.name} — {row.yes_count} {unit}")
    return "\n".join(lines)


async def get_user_stats(
    session: AsyncSession,
    *,
    telegram_id: int,
    chat_id: int,
    tz: ZoneInfo,
    now: datetime | None = None,
) -> UserStats:
    """Load polls and votes from the database and compute stats for a member."""
    user_result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = user_result.scalar_one_or_none()
    if user is None:
        return UserStats(
            yes_count=0, days_tracked=0, current_streak=0, longest_streak=0
        )

    polls_result = await session.execute(
        select(Poll)
        .where(Poll.chat_id == chat_id, Poll.status == "open")
        .order_by(Poll.prayer_date.asc())
    )
    polls = list(polls_result.scalars().all())

    votes_result = await session.execute(
        select(Vote.poll_id, Vote.prayed)
        .join(Poll, Poll.id == Vote.poll_id)
        .where(Vote.user_id == telegram_id, Poll.chat_id == chat_id)
    )
    votes_by_poll_id = {poll_id: prayed for poll_id, prayed in votes_result.all()}

    return compute_user_stats(
        polls=polls,
        votes_by_poll_id=votes_by_poll_id,
        user_created_at=user.created_at,
        tz=tz,
        now=now,
    )


async def get_weekly_leaderboard_text(
    session: AsyncSession,
    *,
    chat_id: int,
    tz: ZoneInfo,
    now: datetime | None = None,
) -> str:
    """Build the formatted Saturday-to-Friday leaderboard message."""
    current_utc = now or datetime.now(timezone.utc)
    local_today = current_utc.astimezone(tz).date()
    week_start, week_end = get_week_bounds(local_today)

    rows_result = await session.execute(
        select(User.first_name, func.count(Vote.poll_id))
        .join(Vote, Vote.user_id == User.telegram_id)
        .join(Poll, Poll.id == Vote.poll_id)
        .where(
            User.show_in_rankings.is_(True),
            Poll.chat_id == chat_id,
            Poll.status == "open",
            Poll.prayer_date >= week_start,
            Poll.prayer_date <= week_end,
            Vote.prayed.is_(True),
        )
        .group_by(User.telegram_id, User.first_name)
    )

    entries = [
        LeaderboardEntry(name=first_name, yes_count=count)
        for first_name, count in rows_result.all()
    ]
    ranked = build_leaderboard_rows(entries)
    return format_leaderboard_message(
        ranked, week_start=week_start, week_end=week_end
    )


async def toggle_user_privacy(
    session: AsyncSession,
    *,
    telegram_id: int,
) -> bool | None:
    """Flip show_in_rankings for a user and return the new boolean value."""
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        return None
    user.show_in_rankings = not user.show_in_rankings
    await session.commit()
    return user.show_in_rankings
