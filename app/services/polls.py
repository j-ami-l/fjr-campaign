import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import PollAnswer
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Poll, Vote
from app.services.users import upsert_user

logger = logging.getLogger(__name__)

POLL_QUESTION = "Did you perform Fajr Salah today?"
POLL_OPTIONS = ["Yes, Alhamdulillah 🤲", "Not today"]
POLL_OPEN_PERIOD_SECONDS = 7200


async def post_daily_fajr_poll(
    session: AsyncSession,
    bot: Bot,
    *,
    chat_id: int,
    tz: ZoneInfo,
    message_thread_id: int | None = None,
    now: datetime | None = None,
) -> dict[str, str | int]:
    """Reserve today's poll row, send the Telegram poll, and update status."""
    if chat_id == 0:
        raise RuntimeError("GROUP_CHAT_ID is not configured.")

    current_utc = now or datetime.now(timezone.utc)
    prayer_date = current_utc.astimezone(tz).date()

    result = await session.execute(
        select(Poll).where(
            Poll.chat_id == chat_id,
            Poll.prayer_date == prayer_date,
        )
    )
    poll = result.scalar_one_or_none()

    if poll is not None:
        if poll.status in ("pending", "open"):
            return {
                "status": "skipped",
                "reason": f"poll already {poll.status}",
                "poll_id": poll.id,
            }
        poll.status = "pending"
        await session.commit()
    else:
        poll = Poll(
            chat_id=chat_id,
            prayer_date=prayer_date,
            status="pending",
        )
        session.add(poll)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return {"status": "skipped", "reason": "poll already exists"}

    try:
        message = await bot.send_poll(
            chat_id=chat_id,
            message_thread_id=message_thread_id,
            question=POLL_QUESTION,
            options=POLL_OPTIONS,
            is_anonymous=False,
            allows_multiple_answers=False,
            open_period=POLL_OPEN_PERIOD_SECONDS,
        )
    except Exception:
        logger.exception("Failed to send daily Fajr poll for %s", prayer_date)
        poll.status = "failed"
        await session.commit()
        raise

    opens_at = now or datetime.now(timezone.utc)
    poll.telegram_poll_id = message.poll.id if message.poll else None
    poll.message_id = message.message_id
    poll.status = "open"
    poll.opens_at = opens_at
    poll.closes_at = opens_at + timedelta(seconds=POLL_OPEN_PERIOD_SECONDS)
    await session.commit()

    return {
        "status": "posted",
        "poll_id": poll.id,
        "telegram_poll_id": poll.telegram_poll_id or "",
    }


async def handle_poll_answer(
    session: AsyncSession,
    *,
    poll_answer: PollAnswer,
    now: datetime | None = None,
) -> str:
    """Record, update, or retract a member's vote on an open Fajr poll."""
    current_utc = now or datetime.now(timezone.utc)

    result = await session.execute(
        select(Poll).where(Poll.telegram_poll_id == poll_answer.poll_id)
    )
    poll = result.scalar_one_or_none()
    if poll is None:
        return "unknown_poll"

    if poll.closes_at is not None and current_utc > poll.closes_at:
        return "late"

    if poll_answer.user is None or poll_answer.user.is_bot:
        return "ignored"

    user = await upsert_user(
        session,
        telegram_id=poll_answer.user.id,
        first_name=poll_answer.user.first_name or "Member",
        username=poll_answer.user.username,
        commit=False,
    )

    if not poll_answer.option_ids:
        await session.execute(
            delete(Vote).where(
                Vote.user_id == user.telegram_id,
                Vote.poll_id == poll.id,
            )
        )
        await session.commit()
        return "retracted"

    prayed = poll_answer.option_ids[0] == 0
    vote_result = await session.execute(
        select(Vote).where(
            Vote.user_id == user.telegram_id,
            Vote.poll_id == poll.id,
        )
    )
    vote = vote_result.scalar_one_or_none()
    if vote is None:
        vote = Vote(
            user_id=user.telegram_id,
            poll_id=poll.id,
            prayed=prayed,
            voted_at=current_utc,
        )
        session.add(vote)
    else:
        vote.prayed = prayed
        vote.voted_at = current_utc

    await session.commit()
    return "recorded"
