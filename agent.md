# Agent Instructions

## Project
A Telegram group bot for self-reported Fajr tracking. Read `plan.md`, `architecture.md`, `feature.md` and `task.md` before changing code.

## Stack
Python 3.12, FastAPI, aiogram 3, SQLAlchemy 2 (async), asyncpg, Alembic, pytest. Deployed on Render with Neon Postgres.

## Working rules
- Do one task from `task.md` at a time, in order.
- Explain new concepts simply; the owner is learning this stack.
- Keep changes small and add tests for business logic.
- Ask before adding a dependency, service or feature.
- Tick a task only after its check passes.

## Code rules
- Use type hints and async I/O.
- Keep business logic in `app/services/`, not in routes or handlers.
- Change the schema only through Alembic migrations.
- Use the ORM or parameterized queries.
- Store times as timezone-aware UTC; derive `prayer_date` using `TIMEZONE`.
- Identify users by `telegram_id`, never by username.

## Must not
- Commit `.env` or print secrets
- Run tests against the production database
- Add APScheduler or any in-process scheduler
- Send a poll before reserving its database row
- Remove secret checks on webhook or job routes

## Commands

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
alembic revision --autogenerate -m "message"
alembic upgrade head
pytest
```

Review every generated migration before applying it.
