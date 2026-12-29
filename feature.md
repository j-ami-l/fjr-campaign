# Features

## Version 1

### Daily poll
Posts "Did you perform Fajr Salah today?" with "Yes, Alhamdulillah 🤲" and "Not today".
- One poll per group per day
- Non-anonymous, one answer, open for 2 hours

### Voting
- Members are registered on their first vote or `/start`
- A member can change or retract a vote while the poll is open

### Commands

| Command | Result |
|---|---|
| `/start` | Registers you and explains what is stored |
| `/me` | Your yes count, days tracked and current streak |
| `/streak` | Current and longest streak |
| `/leaderboard` | Current week's ranking |
| `/privacy` | Shows or hides you in rankings |

Replies to `/me` and `/streak` in the group are visible to everyone there. `/start`, `/me`, `/streak`, and `/privacy` work in the target group and in private DMs (personal stats in DMs use the target group's polls). `/leaderboard` works only in the target group. Commands from other groups are ignored.

### Weekly leaderboard
Posted automatically on Friday at 8:00 PM (`TIMEZONE`). Ranks visible members with at least 1 "Yes" answer in the Saturday–Friday week using standard ranking (1, 1, 3); if nobody has a "Yes", posts a short message saying so. (Change the week range if your group prefers.)

## Scoring rules
- Yes = 1; No or no answer = 0
- A streak counts consecutive posted polls answered Yes
- An open, unanswered poll, or a day with no poll, doesn't break a streak
- Days tracked (for `/me`) counts posted polls in the group from the member's registration date (including the registration day's poll if they voted on it), excluding `failed` or `pending` polls and an open poll they haven't answered yet

## Privacy
- Poll answers are visible to group members, even for those hidden from rankings
- Self-reports are not proof of prayer

## Later
- Monthly and streak leaderboards
- Admin commands
- Support for several groups
- Web dashboard

## Out of scope
Verifying that someone prayed, and automatic Fajr time calculation.
