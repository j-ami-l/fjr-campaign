import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiogram.types import Update
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import close_bot, dp, get_bot
from app.config import get_settings
from app.db import get_db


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
