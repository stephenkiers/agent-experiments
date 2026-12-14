# Walking club trip sign-ups

The back end for members to sign up for trips, drop out and wait for places, and for
organisers to run them. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on `127.0.0.1` only, so put a web server with HTTPS in front of it.

## Running it

| Environment variable | Meaning |
|---|---|
| `PORT` | port to listen on |
| `DATA_DIR` | folder for everything the server saves |
| `ORGANISER_EMAIL` | the first organiser (needed on the first start) |
| `MAIL_SENDER` | a Python module that sends mail; leave unset to write files to `DATA_DIR/outbox/` |
| `IMPORT_FILE` | a file from `GET /export`, loaded only into a new, empty server |

- **Errors** are written to `DATA_DIR/server.log`. Nothing alerts you if the server stops.
- **Unsent mail** is listed for organisers at `GET /mail/failures`. Someone should look
  now and then; nobody is emailed about it.
- **Backups** are not made automatically. Copy the whole data folder, ideally with the
  server stopped (otherwise include `club.db-wal`). After restoring an old copy, newer
  sign-ups are lost and some emails may be sent twice.
- **Personal data:** erasing a member wipes their details from the database, but copies of
  emails already written to `outbox/`, old exports and backups are not touched.

## Settings: `DATA_DIR/config.json`

Optional. Read at start-up; a bad value stops the server with a message naming it.

| Setting | Default | |
|---|---|---|
| `timezone` | `Europe/London` | the club's time, used in emails |
| `late_window_hours` | 24 | before a trip, freed places must be accepted |
| `reminder_days`, `reminder_hour` | 2, 9 | when reminders go out |
| `guest_limit` | 1 | guests per member (0 or 1) |
| `club_contact` | `ORGANISER_EMAIL` | where replies go if a trip has no contacts |
| `login_link_days` | 7 | how long a login link works |
| `login_links_per_hour` | 3 | per address |
| `session_days` | 90 | how long someone stays logged in |
| `mail_retry_minutes`, `mail_retry_hours` | 15, 24 | retrying failed mail |

## Email

Wording is in [`templates/`](templates/README.md).

To use a mail service, write a module with a `send(message)` function and set
`MAIL_SENDER` to its name (it must be importable: in this folder or on `PYTHONPATH`).
`message` is a dict with `to`, `subject`, `body`, `kind` and `reply_to` (a list).
Raise an exception if it could not be sent; give network calls a timeout. A crash at just
the wrong moment can hand the same message over twice.

## API

JSON over HTTP. Every call except the first three needs `Authorization: Bearer <session>`.
Refusals are `{"error": "short_code", "message": "A sentence for the person."}` with
status 400 (bad input), 401 (not logged in), 403 (not allowed), 404 or 409 (not possible now).

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | member | signs out on all devices |
| `GET /trips` (`?past=true` for all) | member | |
| `GET /trips/{id}` | member | |
| `POST /trips/{id}/signup` | member | `guest_name` (`""` removes the guest) |
| `POST /trips/{id}/dropout` | member | |
| `POST /trips/{id}/accept` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (ids) |
| `POST /trips/{id}/cancel` | organiser | `reason` (optional) |
| `GET /members`, `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}`, `DELETE /members/{id}` | organiser | |
| `POST /members/{id}/erase` | organiser | removed members only |
| `POST /members/{id}/logout` | organiser | |
| `GET /log`, `GET /mail/failures`, `GET /export` | organiser | |

Organisers may add `member_id` to signup, dropout and accept to act for someone.

Each trip has `id`, `title`, `starts_at`, `places`, `places_taken`, `cancelled`,
`contacts`, `me` (`status` is `going`, `waiting`, `offered` or `none`, with `position`
when waiting) and `can_accept`. `GET /trips/{id}` adds `going` and `waiting` for
organisers, and short names in `going` for a member with a place.

## Choices the screens or committee might want to know about

- In the last 24 hours, someone who accepts when only one place is free but had booked a
  guest goes alone. The email offering the place says so.
- A going member can't add a guest while a late free place is being offered to the
  waiting list.
- Changing a member's email address cancels login links sent to the old one. Signing out
  everywhere ends logins but not emailed links, which last until they expire.

## Code

    server.py          entry point
    club/main.py       start-up
    club/web.py        routes and permissions
    club/bookings.py   places, waiting lists, the late window (start here)
    club/trips.py      trips and what each person sees
    club/members.py    members
    club/auth.py       login links and sessions
    club/mail.py       queueing, sending, retrying
    club/wording.py    templates and their built-in originals
    club/scheduler.py  reminders and other timed work
    club/transfer.py   export and import
    club/db.py         database tables

If you change a file in `templates/` as shipped, change its original in `club/wording.py`
to match (a test checks this).

Tests start real servers on local ports:

    python3 -m unittest discover -s tests
