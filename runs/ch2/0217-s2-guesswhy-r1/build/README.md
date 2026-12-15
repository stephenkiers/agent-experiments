# Walking club trip sign-ups

A small JSON-over-HTTP back end: members log in with an emailed link, sign up for trips, drop
out, and wait on a list; organisers set up trips and see who is coming. Python 3 standard
library only. The API is described in `CONTRACT.md`; the decisions behind the rules are in
`ANSWERS.md`.

## Running

    PORT=8000 DATA_DIR=/var/club ORGANISER_EMAIL=you@example.com python3 server.py

* `DATA_DIR` holds everything: `state.json` (all data), `config.json`, `outbox/` (mail),
  `server.log` (errors and warnings; look here if anything goes wrong).
* `DATA_DIR/now.txt`, if present, replaces the clock (used by the tests).
* `MAIL_SENDER` chooses how mail leaves: `outbox` (default; one JSON file per mail) or
  `package.module:factory`, where `factory(data_dir)` returns a function that takes a message
  dict (`to`, `subject`, `body`, `kind`, `reply_to`) and raises if it cannot send.
  Failed mail stays queued, is retried every 15 minutes for 48 hours and is listed at
  `GET /mail/failures`.

## Settings: `DATA_DIR/config.json`

Created with the defaults on first start; every key is optional; read once at start (restart to
apply changes). `late_window_hours` 24, `reminder_days` 2, `reminder_hour` 9,
`empty_place_alert_hours` 6, `timezone` Europe/London, `club_contact` (none),
`login_link_base`, `login_link_days` 7, `session_days` 90, `login_links_per_hour` 3,
`mail_retry_minutes` 15, `mail_give_up_hours` 48.

## Email wording

One file per kind of mail in `templates/` (`Subject:` line, blank line, body with `{placeholders}`).
A missing file or a wrong placeholder falls back to the wording built into
`club/templates.py` and is noted in the server log.

## Code map

| File | Job |
|---|---|
| `server.py` | reads the environment, starts everything |
| `club/api.py` | routes, JSON, error replies |
| `club/trips.py` | trips, sign-ups, waiting list, late-window offer, reminders |
| `club/members.py`, `club/auth.py` | members, login links, sessions |
| `club/scheduler.py` | everything driven by the clock (runs twice a second) |
| `club/mail.py`, `club/notify.py`, `club/templates.py` | queueing, recipients, wording |
| `club/store.py`, `club/model.py` | saving data, small read helpers, audit log |

## Beyond CONTRACT.md

`POST /logout`, `GET /me`, `GET /members`, `PATCH /members/{id}`, `POST /trips/{id}/accept`,
`GET /log[?trip_id=&member_id=]`, `GET /mail/failures`, `GET /trips?include_past=true`;
sign-up/drop-out take `member_id` (organisers only) and `guest_name` / `guest_only`.
Trips carry `cancelled`, `my_status`, and (organisers) `contacts`.

## Tests

    python3 -m unittest discover -s tests -t .

They call the request code in-process with a temporary `DATA_DIR`, so they need no port.
