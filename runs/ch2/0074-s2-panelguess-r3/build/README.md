# Walking club trips

The back end for signing up to club trips: waiting lists, one guest each, email
news and reminders. Python 3.9+ standard library only.

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
```

`ORGANISER_EMAIL` is only used on the first start. That organiser's name is
their email address until corrected with `PATCH /members/{id}`.
Members see "A member" for them until then.

## How places work

- First come, first served. A freed place goes to the first person waiting.
- A member and their guest always get places together. If one place is free,
  the next person who needs only one gets it; the pair stay first in line.
- If only pairs are waiting for a single place, it is **offered** to them one at
  a time. The holder may accept it without the guest. The offer lasts
  `claim_hours`, and never runs into the last-day window.
- In the last `late_window_hours` nothing moves by itself. Everyone waiting is
  emailed and the first to accept gets the place.
- Cutting a trip's places removes nobody; the trip is simply over-full.

## API

All bodies are JSON. Refusals are 4xx with `{"error": "..."}`. Every call except
`/health` and the two login calls needs `Authorization: Bearer <session>`.
`CONTRACT.md` has the core calls; this is the full list.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request`, `POST /login` | anyone | links last 7 days, reusable |
| `POST /logout`, `POST /logout/everywhere` | logged in | the second also cancels unused links |
| `GET /members` | organiser | includes removed members (`active: false`) |
| `POST /members` | organiser | a removed member's address restores their record |
| `PATCH /members/{id}` | organiser | `name`, `email`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | switches off; history kept |
| `GET /trips` | logged in | upcoming; `?past=true` for all |
| `POST /trips`, `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /trips/{id}` | logged in | what you see depends on who you are |
| `POST /trips/{id}/signup` | member | `guest_name`: add or rename; `""` removes; omit to leave |
| `POST /trips/{id}/dropout` | member | safe to repeat |
| `POST /trips/{id}/accept` | member | take an offered or late free place |
| `GET /log` | organiser | who did what, and when |
| `GET /mail/failures` | organiser | mail that has not got through |

Organisers can add `"member_id"` to signup, dropout and accept to act for someone.

A trip also carries `cancelled`, `starts_at_local` (club time) and `you` (your
own status). `going` lists for members show only "Mary O." or "Mary O. + guest".

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after editing. A bad or unknown setting stops
the server from starting, with a message saying why.

| Setting | Default | |
|---|---|---|
| `timezone` | `Europe/London` | used in everything sent and shown |
| `club_contact` | empty | reply address for trips with no contacts |
| `late_window_hours` | 24 | |
| `claim_hours` | 24 | |
| `reminder_days`, `reminder_hour` | 2, 9 | club time |
| `max_guests` | 1 | 0 turns guests off |
| `login_links_per_hour` | 3 | |
| `login_link_days`, `session_days` | 7, 90 | |

## Email

**Wording** is in `templates/`, one file per kind: a `Subject:` line, a blank
line, then the text. Changes apply to the next email. `{name}` works everywhere;
trip emails also have `{trip}` and `{when}`. Each file otherwise uses the
`{placeholders}` it ships with; keep to those. If a file is missing or broken,
the built-in wording (`club/templates.py`) is used and `errors.log` says why.

**Sending.** By default each email becomes a JSON file in `DATA_DIR/outbox/`.
To use a real mail service, write a function and set `MAIL_SENDER=module:function`.
It receives a dict with `id`, `to`, `subject`, `body`, `kind` and sometimes
`reply_to` (a list). It should raise if sending fails, and should set a timeout.
Failed mail is retried every 5 minutes for an hour, then hourly for a day.

## Running it

- Errors go to `DATA_DIR/errors.log`. Nothing alerts you if the server stops,
  so run it under something that restarts it.
- There are no built-in backups: copy `DATA_DIR` daily. It holds personal
  details, so keep copies private. The database is `club.db` (with `-wal` and
  `-shm` files), so stop the server while copying, or use
  `sqlite3 club.db ".backup copy.db"`. Restoring an old copy loses later
  sign-ups and may send some emails again.
- It listens on 127.0.0.1 only. Put an HTTPS proxy in front for the internet.

## Code and tests

`club/bookings.py` holds the place rules and reminders, `trips.py` and
`members.py` the records, `mail.py` the queue, `api.py` the HTTP layer.

```sh
python3 -m unittest discover tests
```
