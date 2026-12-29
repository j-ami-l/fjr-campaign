# Architecture

## Overview

```
 cron-job.org
      │  X-Job-Secret
      ▼
 ┌─────────────── Render (FastAPI) ───────────────┐
 │  routes ──▶ services (polls, stats) ──▶ db     │──▶ Neon Postgres (TLS)
 │    ▲              │                            │
 └────┼──────────────┼────────────────────────────┘
      │ webhook      │ Bot API
      └──── Telegram group ◀┘
```

## Layers

| Layer | Files | Responsibility |
|---|---|---|
| HTTP | `main.py` | Routes and secret checks |
| Bot | `bot.py` | Turns Telegram updates into service calls |
| Services | `services/polls.py`, `services/stats.py` | Business rules |
| Data | `db.py`, `models.py` | Sessions, tables, queries |
| Config | `config.py` | Reads and validates environment variables |

Dependencies point downward: routes and handlers call services, and services use the data layer.

## Data model

```
users 1 ──< votes >── 1 polls
```

- `users`: primary key `telegram_id`
- `polls`: unique `(chat_id, prayer_date)` and unique `telegram_poll_id`
- `votes`: primary key `(user_id, poll_id)`

Poll status: `pending` → `open` or `failed`; `failed` can go back to `pending`. A poll is treated as closed once `closes_at` has passed, so no closing job is needed.

## Main flows

**Daily poll:** cron wakes `/health` → calls `/jobs/fajr-poll` → reserve the row → send the poll → save IDs → mark `open`.

**Vote:** Telegram calls the webhook → check the secret → match `telegram_poll_id` → save, update or delete the vote.

**Stats:** command or weekly job → query polls and votes → calculate → reply.

## Failure handling

| Failure | Behavior |
|---|---|
| Render is asleep | Wake-up call first; Telegram retries undelivered webhooks |
| Neon is asleep | Connection resumes; `pool_pre_ping` replaces dead ones |
| Job called twice | Unique constraint blocks a second poll |
| Telegram send fails | Row marked `failed`; the retry call tries again |
| Crash during send | Row stays `pending`; check the group before resetting |
| Same update delivered twice | Vote upsert gives the same result |
