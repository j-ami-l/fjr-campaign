# Fajr Salah Tracker: Project Plan

A Telegram **group** bot that posts a daily Fajr poll, records each member's answer, and reports streaks and leaderboards. Answers are self-reported.

## 1. Architecture

```
cron-job.org ──(secret header)──▶ FastAPI on Render ──▶ Neon Postgres
Telegram group ◀──── polls, stats ──── │
Telegram ──────── webhook ───────────▶ │
```

**Stack:** Python, FastAPI, aiogram 3 (recent version), SQLAlchemy (async) + asyncpg, Alembic. No APScheduler, Redis or dashboard in version 1.

## 2. Key decisions

| Topic | Decision |
|---|---|
| Chat type | Group, because channels don't allow non-anonymous polls |
| Scheduling | External cron, because Render's free service sleeps when idle |
| Poll duration | `open_period=7200`, so Telegram closes it automatically |
| Timezone | `Asia/Dhaka` (change if your community is elsewhere) |
| Statistics | Calculated from votes, with no cached stats table |
| Privacy | Tell members votes are stored; allow opting out of rankings |

## 3. Project structure

```
fjr-bot/
├── app/
│   ├── main.py          # FastAPI app and routes
│   ├── config.py        # environment variables
│   ├── db.py            # engine and sessions
│   ├── models.py
│   ├── bot.py           # commands and poll answers
│   └── services/
│       ├── polls.py
│       └── stats.py
├── alembic/
├── tests/
├── .env                 # never commit
├── .env.example
├── .gitignore
└── requirements.txt
```

## 4. Database

| Table | Columns | Rules |
|---|---|---|
| `users` | `telegram_id` BIGINT, `username`, `first_name`, `show_in_rankings`, `created_at` | Primary key `telegram_id` |
| `polls` | `id`, `chat_id` BIGINT, `prayer_date` DATE, `telegram_poll_id`, `message_id`, `status`, `opens_at`, `closes_at` | Unique `(chat_id, prayer_date)`; unique `telegram_poll_id` |
| `votes` | `user_id`, `poll_id`, `prayed` BOOLEAN, `voted_at` | Primary key `(user_id, poll_id)` |

`telegram_poll_id` and `message_id` are empty until the poll is sent. Use `TIMESTAMPTZ` for all times.

## 5. Routes

| Route | Purpose | Protection |
|---|---|---|
| `GET /health` | Wake-up and health check (no database query) | None |
| `POST /telegram/webhook` | Votes and commands | `X-Telegram-Bot-Api-Secret-Token` |
| `POST /jobs/fajr-poll` | Post today's poll | `X-Job-Secret` |
| `POST /jobs/weekly-leaderboard` | Post rankings | `X-Job-Secret` |

When setting the webhook, include `message` and `poll_answer` in `allowed_updates`.

## 6. Core logic

**Posting the poll**
1. Work out `prayer_date` in the community timezone.
2. Insert a `pending` poll row and commit. If today's row is `pending` or `open`, stop; if `failed`, retry it.
3. Send the poll with `is_anonymous=False` and `allows_multiple_answers=False`.
4. Save the Telegram IDs and mark it `open`. If sending fails, mark it `failed`.

If the app crashes mid-send, check the group before resetting a `pending` row.

**Handling a vote**
1. Find the poll by `telegram_poll_id`; ignore unknown polls.
2. Insert or update the user.
3. Ignore answers received after `closes_at`.
4. If `option_ids` is empty, delete the vote. Otherwise insert or update it.

**Streaks and scores**
- "Yes" scores 1. "No" or no answer scores 0.
- A streak counts consecutive posted polls answered "Yes".
- An open, unanswered poll doesn't break a streak yet.
- A day when the bot posted no poll doesn't break it either.

**Commands:** `/start`, `/me`, `/streak`, `/leaderboard`, `/privacy` (show or hide me in rankings). `/start`, `/me`, `/streak`, and `/privacy` work in the target group and private DMs; `/leaderboard` works only in the target group. Commands from other groups are ignored.

## 7. Deployment

**Environment variables**

```
BOT_TOKEN=
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST/DB?ssl=require
WEBHOOK_SECRET=
JOB_SECRET=
GROUP_CHAT_ID=
TIMEZONE=Asia/Dhaka
BASE_URL=
```

- **Neon:** use the direct connection string at first. Set `pool_pre_ping=True` and `pool_recycle=300`.
- **Render start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Migrations:** run `alembic upgrade head` from your computer before deploying schema changes.

**cron-job.org** (set its timezone to yours)
1. Call `GET /health` about 5 minutes before the poll, to wake Render. This first call may time out, which is fine.
2. Call `POST /jobs/fajr-poll` at the poll time.
3. Call it again a few minutes later as a retry.
4. Schedule the weekly leaderboard for Friday at 8:00 PM (`TIMEZONE`) for the Saturday–Friday week, with its own wake-up call.

Fajr time changes through the year, so review the schedule at least monthly against your local timetable.

## 8. Milestones

| # | Build | Done when |
|---|---|---|
| 1 | FastAPI `/health` on Render | The public URL responds |
| 2 | Neon, models, first migration | Tables exist and the app can query them |
| 3 | Webhook and `/start` | The bot replies, and wrong secrets are rejected |
| 4 | Poll job and vote handling | Voting, changing and retracting all save correctly |
| 5 | Cron schedule | Polls post for 3 days with no duplicates |
| 6 | Streaks and leaderboard | Results match hand-checked test data |

## 9. Safety checklist

- [ ] `.env` is in `.gitignore`
- [ ] Secrets are set in Render's dashboard
- [ ] Both secret headers are checked
- [ ] Logs never print the token or database URL
- [ ] Weekly `pg_dump` backup, kept somewhere private
- [ ] Bot token is rotated if leaked
