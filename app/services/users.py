from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def upsert_user(
    session: AsyncSession,
    *,
    telegram_id: int,
    first_name: str,
    username: str | None,
    commit: bool = True,
) -> User:
    """Create or update a Telegram user record by telegram_id."""
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            telegram_id=telegram_id,
            first_name=first_name,
            username=username,
        )
        session.add(user)
    else:
        user.first_name = first_name
        user.username = username

    if commit:
        await session.commit()
        await session.refresh(user)
    else:
        await session.flush()
    return user
