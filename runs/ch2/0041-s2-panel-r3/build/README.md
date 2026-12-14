# Club trip sign-ups (back end)

Members sign up for trips, drop out and queue for full ones; organisers run the trips.
JSON over HTTP, Python 3.9+ standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

The server listens on 127.0.0.1 only. Put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used to create the first organiser.

Tests: `python3 -m unittest discover tests`

To load the existing member list: `python3 tools/import_members.py ./data members.csv`
(columns `email,name,phone`).

## Settings: `DATA_DIR/config.json`

Written with the defaults on first start. Changes apply without a restart. A bad value
is logged and the default used; a file that is not valid JSON is ignored while running,
and stops the server from starting.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and reminders |
| `club_contact` | `committee@club.example` | **Change this.** Reply address when a trip has no contacts |
| `site_url` | `https://club.example` | Start of the links in emails |
| `late_window_hours` | 24 | Before a trip: freed places are offered, not given |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `max_guests` | 1 | Guests per member per trip |
| `login_link_days` | 7 | How long an emailed link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per address |

## Email

Wording is in `templates/`, one file per kind: first line `Subject: ...`, then the text.
Words starting `$` are filled in (`$name`, `$title`, `$date`, `$time`, `$link` and so on;
use the ones already in that file). Write `$$` for a dollar sign.

Mail is written to `DATA_DIR/outbox/` by default. To use a real service, add a module in
`club/senders/` (see its `__init__.py`) and set the `MAIL_SENDER` environment variable.
Failed mail is retried for about a day and listed at `GET /mail/failures`.

## The rules

- First come, first served. A freed place goes to the first person waiting who fits.
  A member with a guest needs two places; they are passed over but keep their turn.
- In the late window everyone waiting is emailed and the first to `accept` wins. While
  someone waiting could take a free place, newcomers join the list instead of taking it.
- Members can drop out up to the start. Once a trip starts, nothing about it changes
  except its contacts.
- Organisers cannot book past the limit; raise `places` instead (the waiting list gets
  first call). Lowering `places` removes nobody.
- Cancelling cannot be undone. Changes of title, time or meeting point are emailed; a
  change of time also brings a new reminder.
- Removed members are switched off, not erased. Adding the same address again revives
  the same record. The last organiser cannot be removed or demoted.

## API beyond `CONTRACT.md`

All need `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` brings a guest; organisers may add `member_id` |
| `POST /trips/{id}/dropout` | member | `guest_only: true` removes just the guest; `member_id` as above |
| `POST /trips/{id}/accept` | member | Take a place in the late window; `member_id` as above |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Also `description`, `meeting_point`, `contacts` (member ids) |
| `POST /trips/{id}/cancel` | organiser | Optional `reason` |
| `GET /trips?past=true` | member | Includes trips that have started |
| `GET /me` | member | Your own record |
| `GET /members` | organiser | Everyone, including removed (`active: false`) |
| `PATCH /members/{id}` | organiser, or yourself | Yourself: `name`, `phone` only |
| `POST /logout` | member | `everywhere: true` ends all sessions and login links |
| `GET /log` | organiser | History; filter with `?trip_id=` and `?member_id=` |
| `GET /mail/failures` | organiser | Mail that has not got through |

A trip also carries `starts_at_local`, `cancelled`, `cancel_reason`, `contacts` and `you`
(your status, queue position and guests).

## Looking after it

- Everything is in `DATA_DIR/club.db` (SQLite) and `config.json`. Back up with
  `sqlite3 club.db ".backup copy.db"`. Restoring an old copy loses later sign-ups and
  may send some emails again.
- Errors go to standard error; run it under something that restarts it and keeps the log.
  `GET /health` can be used for monitoring.
- Not built: payments, membership checks, emergency contacts or medical notes, attendance
  records, and erasing a person's details on request. The committee should decide on the
  last of these, and on whether under-18s come on trips.
