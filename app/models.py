from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    """Telegram group member tracked by telegram_id."""

    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    show_in_rankings: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    votes: Mapped[list["Vote"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Poll(Base):
    """Daily Fajr poll posted to a Telegram group."""

    __tablename__ = "polls"
    __table_args__ = (
        UniqueConstraint("chat_id", "prayer_date", name="uq_polls_chat_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    prayer_date: Mapped[date] = mapped_column(Date, nullable=False)
    telegram_poll_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True
    )
    message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    opens_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closes_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    votes: Mapped[list["Vote"]] = relationship(
        back_populates="poll", cascade="all, delete-orphan"
    )


class Vote(Base):
    """Member's vote on a specific Fajr poll."""

    __tablename__ = "votes"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        primary_key=True,
    )
    poll_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("polls.id", ondelete="CASCADE"),
        primary_key=True,
    )
    prayed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    voted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="votes")
    poll: Mapped["Poll"] = relationship(back_populates="votes")
