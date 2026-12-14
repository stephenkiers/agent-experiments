# Walking club trip sign-up

The back end for signing up to trips: waiting lists, offers, reminders and email.
Python 3.9 or later, standard library only (plus the system's time zone data).

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. To reach it from outside, put a web server with HTTPS in front.

Tests (no port or network needed):

    python3 -m unittest

## Settings

Environment variables:

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. |
| `ORGANISER_EMAIL` | The first organiser. Needed on the first start. |
| `AUTH` | `link` (default): log in with an emailed link. `header`: trust `X-Member-Email`. |
| `MAIL_SENDER` | Name of a Python module with `send(message)`. Default: write to `DATA_DIR/outbox/`. |
| `IMPORT_FILE` | An export to load. Only used while `DATA_DIR` has no data. |

**`AUTH=header` trusts whatever the header says.** Use it only when the server can be reached
solely through the system that logs people in and sets that header.

`DATA_DIR/config.json` holds the club's own values. All are optional, and it is read at start:

| Key | Default | |
|---|---|---|
| `club_name` | `Walking Club` | |
| `timezone` | `Europe/London` | All times shown and mailed use it. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out. |
| `late_window_hours` | 24 | Inside this, a free place goes to whoever accepts first. |
| `claim_hours` | 24 | How long a place is held for someone with a guest. |
| `empty_place_alert_hours` | 6 | When organisers hear of a place still empty. |
| `guest_limit` | 1 | Guests per member per trip. |
| `club_contact` | first organiser | Gets replies when a trip has no contact. |

A wrong setting stops the server with a line saying why.

Email wording is in `templates/`: the first line is the subject, the rest is the body. Each
may use `$club_name $name $trip $when $contacts $link $status $claim_by $free`
(write `$$` for a dollar sign). Restart after a change.

## How places work

The rules are all in `club/places.py`, described at the top of that file. In short: a free
place goes to the first person waiting who fits; a member with a guest who does not fit is
offered it alone; in the last day it is first to accept. Nobody is ever removed by cutting
the number of places, and nothing changes once a trip has started.

## Calls

JSON in and out; all but the first three need `Authorization: Bearer <session>`.
A refusal has a `message` that can be shown to the member as it is.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request`, `POST /login` | anyone | `{"email"}`, then `{"token"}` |
| `GET /trips`, `GET /trips/{id}` | member | `?past=true` includes past trips. `me` is your own state. |
| `POST /trips/{id}/signup` | member | `guest_name` optional; send again with it to add a guest. |
| `POST /trips/{id}/dropout`, `/accept` | member | Organisers may add `member_id` to these and to sign-up. |
| `POST /trips`, `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`; `PATCH` also `contacts` (organiser ids). A time without an offset is club time. |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /members`, `POST /members`, `DELETE /members/{id}` | organiser | Removing switches the member off and keeps history. |
| `GET /log` | organiser | What organisers did, and when. |
| `GET /mail/failures` | organiser | Mail that could not be sent. It is kept, not retried. |
| `GET /export` | organiser | Everything, as one JSON document. |

## Data and code

Everything is in `DATA_DIR/club.db` (SQLite). Back up with `GET /export`, or copy the whole
folder while the server is stopped. The export holds names and phone numbers, so look after it.

| File in `club/` | What it does |
|---|---|
| `main.py`, `web.py`, `api.py` | Start-up, HTTP, and the list of calls |
| `places.py`, `timers.py` | Who gets a place; reminders and alerts |
| `bookings.py`, `trips.py`, `members.py`, `auth.py` | What each call does |
| `mail.py`, `service.py` | Templates, queue, sending |
| `config.py`, `clock.py`, `db.py`, `portability.py` | Settings, time, storage, export/import |
