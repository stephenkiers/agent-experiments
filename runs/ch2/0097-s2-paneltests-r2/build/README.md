# Walking club trips

The back end for trip sign-ups: members, trips, places, waiting lists and email.
Python 3.11 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=/srv/club ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` is only used the very first time, to create the first organiser (named
"Organiser"). The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.

**Email is not really sent yet.** Each message is written to `DATA_DIR/outbox/` until a mail
service is connected (see below).

- **Errors** are written to `DATA_DIR/server.log`. Nothing alerts anyone, so look now and then, and
  check `GET /mail/failures`.
- **Backups**: the service makes none. Copy `DATA_DIR` daily (`sqlite3 club.db ".backup copy.db"`
  is safest while running). Restoring may lose recent sign-ups or send some emails twice.

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after changing it; the server says what is wrong and will not start
if a setting is invalid.

| Setting | Usual | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | for everything written to people |
| `late_window_hours` | 24 | before a trip, when free places go to whoever accepts first |
| `claim_hours` | 24 | how long one free place is offered to someone with a guest |
| `reminder_days`, `reminder_hour` | 2, 9 | when reminders go |
| `max_guests` | 1 | 0 or 1; more than one would need code changes |
| `login_links_per_hour` | 3 | per address |
| `login_link_days`, `session_days` | 7, 90 | |
| `mail_retry_hours` | 24 | then the email stays on the failures list |
| `club_contact` | `null` | replies for trips with no contacts; `null` means the longest-standing organiser |
| `mail_sender` | `outbox` | or set the `MAIL_SENDER` environment variable |

## Email wording

One file per email in `templates/`; edits apply to the next email. The first line is
`Subject: ...`. Words starting with `$` are filled in (`$name`, `$trip`, `$when`, `$reply_to` and
others already in the file); write `$$` for a dollar sign. If a file is broken, the copy in
`club/original_wording/` is used and the problem is logged.

## Connecting a mail service

Write a class with a `send(message, mail_id)` method that raises if it fails, and start with
`MAIL_SENDER=your.module:YourSender`. It is built with the data folder as its only argument.
`message` has `to`, `subject`, `body`, `kind` and `reply_to` (a list, for the Reply-To header).
Failed sends are retried. Give your network calls a timeout.

## API

JSON over HTTP. `CONTRACT.md` has the basic calls; everything but login needs
`Authorization: Bearer <session>`. Refusals are `{"error": "..."}` with a message fit to show.

Beyond the contract:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` adds or renames a guest |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` removes just the guest |
| `POST /trips/{id}/accept` | member | take a free place that was offered |
| the three above | organiser | add `member_id` to act for someone |
| `GET /trips?past=1` | member | include past trips |
| `PATCH /trips/{id}` | organiser | also `contacts`: a list of organiser ids |
| `POST /trips/{id}/cancel` | organiser | optional `reason` |
| `GET /members` (`?removed=1`) | organiser | |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser` |
| `POST /logout`, `POST /logout/all` | member | this device, or all |
| `POST /members/{id}/logout` | organiser | for a lost phone |
| `GET /log`, `GET /mail/failures` | organiser | history; unsent email |

Trips also carry `cancelled`, `my_status`, and when waiting `position` and `can_accept`.

## The code

| File | What is in it |
|---|---|
| `club/places.py` | who gets a free place and when, and reminders: start here |
| `club/bookings.py` | sign up, drop out, accept |
| `club/trips.py`, `club/members.py` | trips; members and login |
| `club/api.py` | routes and permissions |
| `club/mail.py`, `club/wording.py` | sending and retrying; templates |
| `club/app.py`, `club/operation.py` | timer and transactions |

## Tests

    python3 -m unittest discover tests

`tests/test_cases.py` has one test per example in `CASES.md`. They start `server.py` for real; where
a sandbox forbids opening a port, they run the same application inside the test process.
