from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, PollAnswer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.services.polls import handle_poll_answer
from app.services.stats import (
    get_user_stats,
    get_weekly_leaderboard_text,
    toggle_user_privacy,
)
from app.services.users import upsert_user

router = Router()
dp = Dispatcher()
dp.include_router(router)

_bot: Bot | None = None


def get_bot() -> Bot:
    """Return the shared aiogram Bot instance, creating it on first use."""
    global _bot
    if _bot is None:
        token = get_settings().bot_token.strip()
        if not token:
            raise RuntimeError("BOT_TOKEN is not configured.")
        _bot = Bot(token=token)
    return _bot


async def close_bot() -> None:
    """Close the shared Bot HTTP session if it was initialized."""
    global _bot
    if _bot is not None:
        await _bot.session.close()
        _bot = None


def is_allowed_chat(
    chat_id: int,
    chat_type: str,
    target_group_id: int,
    *,
    group_only: bool = False,
) -> bool:
    """Return True if a command from this chat should be handled."""
    if chat_type == "private":
        return not group_only
    if chat_type in ("group", "supergroup"):
        return target_group_id != 0 and chat_id == target_group_id
    return False


@router.message(CommandStart())
async def handle_start(message: Message, session: AsyncSession) -> None:
    """Register the user and explain what data is stored."""
    settings = get_settings()
    if not is_allowed_chat(
        message.chat.id, message.chat.type, settings.group_chat_id
    ):
        return

    if message.from_user is None or message.from_user.is_bot:
        return

    await upsert_user(
        session,
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name or "Member",
        username=message.from_user.username,
    )

    await message.answer(
        "Assalamu Alaikum! You are now registered for the Fajr Salah Tracker.\n\n"
        "What we store: your Telegram ID, first name, username, and your answers "
        "to the daily Fajr poll.\n\n"
        "Commands:\n"
        "/me - your Yes count, days tracked, and current streak\n"
        "/streak - your current and longest streak\n"
        "/leaderboard - this week's rankings (group only)\n"
        "/privacy - show or hide yourself in rankings"
    )


@router.message(Command("me"))
async def handle_me(message: Message, session: AsyncSession) -> None:
    """Reply with the member's Yes count, days tracked, and current streak."""
    settings = get_settings()
    if not is_allowed_chat(
        message.chat.id, message.chat.type, settings.group_chat_id
    ):
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    await upsert_user(
        session,
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name or "Member",
        username=message.from_user.username,
    )
    stats = await get_user_stats(
        session,
        telegram_id=message.from_user.id,
        chat_id=settings.group_chat_id,
        tz=settings.tz,
    )
    name = message.from_user.first_name or "Member"
    await message.answer(
        f"{name}'s Fajr stats:\n"
        f"Yes count: {stats.yes_count}\n"
        f"Days tracked: {stats.days_tracked}\n"
        f"Current streak: {stats.current_streak}"
    )


@router.message(Command("streak"))
async def handle_streak(message: Message, session: AsyncSession) -> None:
    """Reply with the member's current and longest streak."""
    settings = get_settings()
    if not is_allowed_chat(
        message.chat.id, message.chat.type, settings.group_chat_id
    ):
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    await upsert_user(
        session,
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name or "Member",
        username=message.from_user.username,
    )
    stats = await get_user_stats(
        session,
        telegram_id=message.from_user.id,
        chat_id=settings.group_chat_id,
        tz=settings.tz,
    )
    name = message.from_user.first_name or "Member"
    await message.answer(
        f"{name}'s Fajr streaks:\n"
        f"Current streak: {stats.current_streak}\n"
        f"Longest streak: {stats.longest_streak}"
    )


@router.message(Command("leaderboard"))
async def handle_leaderboard(message: Message, session: AsyncSession) -> None:
    """Reply with the current Saturday-to-Friday leaderboard (group only)."""
    settings = get_settings()
    if not is_allowed_chat(
        message.chat.id,
        message.chat.type,
        settings.group_chat_id,
        group_only=True,
    ):
        return

    text = await get_weekly_leaderboard_text(
        session,
        chat_id=settings.group_chat_id,
        tz=settings.tz,
    )
    await message.answer(text)


@router.message(Command("privacy"))
async def handle_privacy(message: Message, session: AsyncSession) -> None:
    """Toggle whether the member appears in the weekly leaderboard."""
    settings = get_settings()
    if not is_allowed_chat(
        message.chat.id, message.chat.type, settings.group_chat_id
    ):
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    await upsert_user(
        session,
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name or "Member",
        username=message.from_user.username,
    )
    visible = await toggle_user_privacy(
        session, telegram_id=message.from_user.id
    )
    if visible:
        await message.answer("You are now visible in the weekly leaderboard.")
    else:
        await message.answer(
            "You are now hidden from the weekly leaderboard. "
            "(Note: group poll answers themselves remain non-anonymous.)"
        )


@router.poll_answer()
async def on_poll_answer(
    poll_answer: PollAnswer, session: AsyncSession
) -> None:
    """Handle incoming poll votes, changes, and retractions."""
    await handle_poll_answer(session, poll_answer=poll_answer)
