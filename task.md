# Tasks

## 1. Foundation
- [ ] Create the repo, virtual environment, `.gitignore`, `.env.example`, `requirements.txt`
- [ ] Add `config.py` and `GET /health`
- [ ] Deploy to Render
- **Check:** the public `/health` URL responds

## 2. Database
- [ ] Create the Neon project
- [ ] Add `db.py` and `models.py` with all constraints
- [ ] Set up Alembic and run the first migration
- **Check:** tables exist in Neon; a duplicate `(chat_id, prayer_date)` is rejected

## 3. Telegram
- [ ] Create the bot with BotFather and add it to a test group
- [ ] Add the webhook route with secret check
- [ ] Set the webhook with `message` and `poll_answer` updates
- [ ] Add `/start`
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
- [ ] Write streak and score tests first
- [ ] Add `/me`, `/streak`, `/leaderboard`, `/privacy`
- [ ] Add the weekly leaderboard job and schedule it
- **Check:** results match a hand calculation

## 7. Launch
- [ ] Set up a weekly `pg_dump` and test a restore
- [ ] Review logs for leaked secrets
- [ ] Tell members what is stored
- [ ] Point the bot at the real group
