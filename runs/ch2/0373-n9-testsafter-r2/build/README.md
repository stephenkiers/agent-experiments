# Walking club trip sign-ups (back end)

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Python 3.9+, standard library only. It listens on 127.0.0.1. `ORGANISER_EMAIL` is needed only on
the first start. The first organiser is named "Organiser"; change that with `PATCH /members/{id}`.

    python3 -m unittest discover tests

## Code

| File | What is in it |
|---|---|
| `club/api.py` | Routes, authentication, JSON |
| `club/trips.py` | Trips, bookings, waiting list, late offers, reminders |
| `club/members.py` | Members, login links, sessions, removal and erasure |
| `club/mail.py` | Templates, mail queue, delivery and retries |
| `club/core.py` | Database schema, clock, refusals |
| `club/config.py` | Settings and their checks |
| `club/main.py` | Start-up and the timer |

## Settings: `DATA_DIR/config.json`

Created on first start. Changes need a restart; a mistake stops the server with a message.

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Zone for times in emails and for the reminder hour |
| `late_window_hours` | 24 | Before a trip, free places are offered round, not handed out |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `empty_place_alert_hours` | 6 | Contacts are told if a place is empty and people are waiting |
| `contact_notice_days` | 2 | Contacts get drop-out, promotion and offer news from this point |
| `guest_limit` | 1 | Guests per member: 0 or 1 |
| `login_link_days`, `session_days` | 7, 90 | How long links and logins last |
| `login_links_per_hour` | 3 | Per email address |
| `mail_retry_hours` | 24 | How long a failed email is retried |
| `club_contact` | `null` | Reply address when a trip has no contacts |
| `signup_closes_hours` | 0 | Sign-ups and new guests are refused (409 `signup_closed`) less than this many hours before a trip, for organisers acting for members too; 0 means open until it starts. Drop-outs and accepting an offered place still work |

## Email

By default each email is written to `DATA_DIR/outbox/`. To use a mail service, set `MAIL_SENDER`
to an importable Python module with `send(message)`; `message` has `to`, `subject`, `body`, `kind`
and `reply_to` (a list). Raise an exception if it can't be sent, and give network calls a timeout:
emails are sent one at a time. Organisers see failures at `GET /mail/failures`.

The wording is in `templates/<kind>.txt`: a `Subject:` line, a blank line, then the message.
Placeholders: `$name $trip_title $starts_at $old_starts_at $meeting_point $link $position $reason
$member_name $news` (write `$$` for a dollar sign). A broken file is replaced by the standard
wording and noted in `DATA_DIR/error.log`.

## Endpoints beyond `CONTRACT.md`

`POST /logout`, `POST /logout/all`, `GET /me`, `GET /me/trips`, `GET /members`, `PATCH /members/{id}`,
`POST /members/{id}/erase`, `POST /trips/{id}/accept`, `POST /trips/{id}/copy`, `POST /trips/{id}/reopen`, `GET /log`, `GET /mail/failures`, `GET /stats`,
`GET /trips?past=true`. Organisers can pass `member_id` to sign-up, drop-out and accept.

## Running it

Nothing alerts anyone if the server stops: check `GET /health` and read `DATA_DIR/error.log`.
It makes no backups. Back up `DATA_DIR`, which holds members' personal details, and keep it private.
There is no HTTPS here, so put it behind a web server that provides it.
