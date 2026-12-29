import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiogram.types import Update
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import close_bot, dp, get_bot
from app.config import get_settings
from app.db import get_db
from app.services.polls import post_daily_fajr_poll


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown resources."""
    yield
    await close_bot()


app = FastAPI(title="Fajr Salah Tracker", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    """Wake-up and health check endpoint (no database query)."""
    return {"status": "ok"}


@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_telegram_bot_api_secret_token: str | None = Header(
        default=None, alias="X-Telegram-Bot-Api-Secret-Token"
    ),
) -> dict[str, bool]:
    """Receive Telegram webhook updates after verifying the secret header."""
    secret = get_settings().webhook_secret
    if not secret or not x_telegram_bot_api_secret_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook secret.",
        )
    if not hmac.compare_digest(x_telegram_bot_api_secret_token, secret):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook secret.",
        )

    payload = await request.json()
    bot = get_bot()
    update = Update.model_validate(payload, context={"bot": bot})
    await dp.feed_update(bot, update, session=db)
    return {"ok": True}


def _verify_job_secret(x_job_secret: str | None) -> None:
    """Verify the X-Job-Secret header for scheduled job endpoints."""
    secret = get_settings().job_secret
    if not secret or not x_job_secret:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid job secret.",
        )
    if not hmac.compare_digest(x_job_secret, secret):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid job secret.",
        )


@app.post("/jobs/fajr-poll")
async def trigger_fajr_poll(
    db: AsyncSession = Depends(get_db),
    x_job_secret: str | None = Header(default=None, alias="X-Job-Secret"),
) -> dict[str, str | int]:
    """Post today's Fajr poll if not already posted."""
    _verify_job_secret(x_job_secret)
    settings = get_settings()
    bot = get_bot()
    return await post_daily_fajr_poll(
        db,
        bot,
        chat_id=settings.group_chat_id,
        tz=settings.tz,
    )
