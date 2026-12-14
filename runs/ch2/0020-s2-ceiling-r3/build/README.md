# Trip sign-up

The back end for a walking club's trips: sign-up, drop-out, waiting lists, email.
Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

## Settings

Environment:

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Where to listen (127.0.0.1 only) and where everything is kept. |
| `ORGANISER_EMAIL` | The first organiser. |
| `MAIL_SENDER` | A Python module with `send(message)`. Without it, mail is written to `DATA_DIR/outbox/`. A sender should raise on failure and use a timeout. |
| `AUTH=header` | Trust the `X-Member-Email` header instead of emailing login links. **Only** behind a proxy that sets or strips that header itself. |
| `IMPORT_FILE` | A file saved from `GET /export`, loaded when `DATA_DIR` has no data yet. |

`DATA_DIR/config.json` (all optional, read at start; restart after a change):

| Key | Default | |
|---|---|---|
| `club_name` | `Walking Club` | |
| `timezone` | `Europe/London` | All times in mail and replies. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes. |
| `late_window_hours` | 24 | Inside this, free places go to the first to accept. |
| `claim_hours` | 24 | How long one free place is held for a member with a guest. |
| `empty_place_alert_hours` | 6 | When the trip's contacts hear of places still empty. |
| `guest_limit` | 1 | Guests per member per trip. |
| `club_contact` | first organiser | Replies go here if a trip has no contacts. |

Email wording is in `templates/`, one file per kind of mail, also read at start.
The first line is the subject. `$name`, `$trip`, `$when` and so on are filled in;
a misspelt one stops the server starting.

## How places work

A free place goes to the first person waiting whose booking fits. If only members
with guests are waiting for one place, it is offered to each in turn. In the last
24 hours everyone waiting is told and the first to accept gets it. Cutting the
number of places never removes anyone. The exact rules are at the top of
`club/bookings.py`.

## For whoever builds the screens

`CONTRACT.md` lists the basic calls. Also:

- Log in with `Authorization: Bearer <session>`. Every refusal has a `message` that can be shown as it is.
- `POST /trips/{id}/signup` takes `guest_name`; sending it later adds the guest.
- `POST /trips/{id}/accept` takes an offered place.
- Organisers add `member_id` to signup, dropout or accept to act for someone.
- `GET /trips?past=true` includes past trips. Times carry the club's UTC offset.
- A trip has `cancelled` and `contacts` (organiser ids, changed with `PATCH`).
- `GET /trips/{id}` has `me.status`: `going`, `waiting` (with `position`), `offered` or `none`.
- Organisers only: `GET /members`, `GET /log`, `GET /mail/failures`, `GET /export`.

Failed mail is kept and listed, not retried. Login links are removed from it.

## Running it for real

It speaks plain HTTP, so put it behind a web server that does HTTPS. To back up,
save `GET /export`, or copy `DATA_DIR` while the server is stopped.

## Code and tests

| File | Holds |
|---|---|
| `club/bookings.py` | Places, waiting, offers, reminders |
| `club/trips.py`, `club/members.py` | Trips; members and the organiser log |
| `club/auth.py`, `club/mail.py` | Logging in; email |
| `club/web.py` | Routes, input checks, permissions |
| `club/db.py`, `club/transfer.py` | Storage; export and import |
| `club/app.py`, `club/config.py`, `club/clock.py` | Start-up and timer; settings; time |

    python3 -m unittest discover tests
