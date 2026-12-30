# Tasks

## 1. Foundation
- [x] Create the repo, virtual environment, `.gitignore`, `.env.example`, `requirements.txt`
- [x] Add `config.py` and `GET /health`
- [x] Deploy to Render
- **Check:** the public `/health` URL responds

## 2. Database
- [x] Create the Neon project
- [x] Add `db.py` and `models.py` with all constraints
- [x] Set up Alembic and run the first migration
- **Check:** tables exist in Neon; a duplicate `(chat_id, prayer_date)` is rejected

## 3. Telegram
- [x] Create the bot with BotFather and add it to a test group
- [x] Add the webhook route with secret check
- [x] Set the webhook with `message` and `poll_answer` updates
- [x] Add `/start`
- **Check:** `/start` replies; a wrong secret is rejected

## 4. Polls and votes
- [ ] Add the poll service and `/jobs/fajr-poll` with secret check
- [ ] Handle vote, change and retraction
- [ ] Test late and unknown-poll answers
- **Check:** calling the job twice posts one poll; votes match the database

## 5. Automation
- [ ] Add cron-job.org wake-up, poll and retry jobs
- **Check:** 3 days of polls, no misses or duplicates

## 6. Statistics
- [x] Write streak and score tests first
- [x] Add `/me`, `/streak`, `/leaderboard`, `/privacy`
- [x] Add the weekly leaderboard job and schedule it
- **Check:** results match a hand calculation

## 7. Launch
- [ ] Set up a weekly `pg_dump` and test a restore
- [ ] Review logs for leaked secrets
- [ ] Tell members what is stored
- [ ] Point the bot at the real group
