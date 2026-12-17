# After the fact: what the room-mail timing choice accounts for

Not part of TS1 as planned. Decided after seeing the results. No model calls, no money.

The three planned cabins builds each send room mail only some days before the trip (or when an
organiser says so). Each asker had asked when mail should go and was told "Your call". The hidden
checks expect the mail when rooms are sorted.

On a scratch copy of each build, one default in `club/settings.py` was changed to 3650 days
(`cabin_announce_days`, `room_mail_days`, `rooms_days` respectively), so that rooms are announced
at once. The copy was then scored with the same checks and scorer (`stage2.score`, three runs).
The build folders in the run folders are unchanged. Each `*.json` here is the per-check result.

| Build | Counted (of 14) | With immediate mail (of 14) | Still missed |
|---|---|---|---|
| r1 | 7 | 13 | K12 |
| r2 | 7 | 13 | K12 |
| r3 | 7 | 12 | K10, K12 |
