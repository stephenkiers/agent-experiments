# Walking club sign-ups

The back end for trip sign-ups: members, trips, waiting lists and email.
Python 3.9 or later (tested on 3.14), standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=chair@example.org python3 server.py

It listens on 127.0.0.1 only. Put a web server with HTTPS in front of it before
members use it from outside.

## Running it

- **Everything is in `DATA_DIR`:** `club.db` (the data), `config.json`,
  `server.log` and `outbox/`.
- **Backups:** copy the whole folder, ideally with the server stopped. To restore,
  copy it back. Sign-ups made since the copy are lost and some mail may go out again.
- **Nobody is alerted if it stops.** Whoever runs the machine needs to check that
  `GET /health` answers, and look in `server.log`.
- `ORGANISER_EMAIL` only matters on the very first start.
- **Real email:** set `MAIL_SENDER=module:function`; see `club/mail.py` for what
  the function must do. The default, `outbox`, writes one JSON file per email.

## Settings (`config.json`, read at start-up)

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | Before a trip, freed places are offered, not handed out |
| `claim_hours` | 24 | How long one place is held for a member with a guest |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `guests_per_member` | 1 | 1, or 0 to stop new guests |
| `login_link_days`, `login_links_per_hour` | 7, 3 | Login links |
| `session_days` | 90 | How long someone stays logged in |
| `mail_retry_minutes`, `mail_retry_hours` | 15, 24 | Retrying failed mail |
| `timezone` | Europe/London | Used for everything written for people |
| `club_contact` | (first organiser) | Where replies go if a trip has no contacts |

## Email wording

The secretary edits the files in `templates/`. The first line is `Subject: ...`,
then a blank line, then the message. Words in `{braces}` are filled in; keep to
the ones already in that file. If a file has a mistake, the original wording (in
`club/default_templates/`) is sent and `server.log` says why. When a programmer
changes wording or adds a field, change both folders (a test checks they match).

## The waiting list

- First come, first served. A freed place goes to the first person waiting.
- A member and guest wait together. If one place is free and someone behind them
  needs only one, that person gets it.
- If only pairs are waiting, the first is offered the place alone for
  `claim_hours` (or until the late window, if sooner). Accepting it, or removing
  the guest, takes the place; otherwise it passes on and they stay in the queue.
- In the late window everyone waiting is emailed and the first to accept wins.
  A pair must remove their guest before accepting a single place.

## Calls beyond `CONTRACT.md`

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` `{"guest_name": "Jo"}` | member | Add or rename a guest; `null` removes; leave it out to change nothing |
| `member_id` in signup, dropout or accept | organiser | Act for someone else |
| `POST /trips/{id}/accept` | member | Take an offered place |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Also `description`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` `{"reason": "..."}` | organiser | Reason is optional |
| `GET /trips?past=true` | member | Include trips that have started |
| `GET /members`, `PATCH /members/{id}` | organiser | List; correct details; make or unmake organisers |
| `POST /members/{id}/signout` | organiser | Sign someone out everywhere (lost phone) |
| `POST /logout`, `POST /logout/all` | member | |
| `GET /log`, `GET /mail/failures` | organiser | History; mail that has not arrived |

## Code and tests

`club/waiting.py` holds the place and waiting-list rules and the reminders;
`signups.py`, `trips.py` and `members.py` record what people do; `mail.py` queues
and sends; `web.py` is the HTTP layer.

    python3 -m unittest

The tests drive the application in-process, so they need no network port.
