# Walking club trips

The back end for trip sign-ups: members, trips, waiting lists and emails.
Python 3.9 or later, standard library only (it uses the machine's time zone database).

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

The server listens on 127.0.0.1 only. To reach it from elsewhere, put a web server
with HTTPS in front of it. `ORGANISER_EMAIL` is used on the first start only; give
that organiser their real name with `PATCH /members/1`.

## Looking after it

- Nothing alerts you if it stops. Check `GET /health` and read `DATA_DIR/error.log`.
- Look at `GET /mail/failures` from time to time: nobody is emailed about failed mail.
- There are no backups. Copy `DATA_DIR` while the server is stopped. Restoring an old
  copy loses later sign-ups and may send some emails again.

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after changing it. A mistake, or an unknown name,
stops the server from starting with a message saying what is wrong.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Zone for times in emails and the reminder hour |
| `club_contact` | `null` | Reply address when a trip has no contacts |
| `late_window_hours` | 24 | Freed places are offered, not given, this close to a trip |
| `empty_place_alert_hours` | 6 | When contacts hear a place is still empty |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes (club time) |
| `contact_notice_days` | 2 | When contacts start hearing of changes |
| `guest_limit` | 1 | Guests per member (0 or 1) |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per address |
| `mail_retry_hours` | 24 | How long failed mail is retried |

## Email wording

One file per kind of email in `templates/`. Changes apply to the next email, with no
restart. The first line is `Subject: ...`, then a blank line, then the message.
You can use `$name`, `$trip_title`, `$starts_at`, `$old_starts_at`, `$meeting_point`,
`$link`, `$position`, `$reason`, `$member_name` and `$news`. Write `$$` for a dollar
sign. `$news` is the sentence that says what happened, so keep it where it is used.
`login.txt` must contain `$link`. If a file is broken, the standard wording (in
`club/wording.py`) is sent and `error.log` says why.

## Using a real mail service

Set `MAIL_SENDER` to the name of a Python module (importable from this folder or
`PYTHONPATH`) with a function `send(message)`. `message` is a dict with `to`,
`subject`, `body`, `kind` and `reply_to` (a list, possibly empty). Raise an exception
if it cannot be sent, and it will be retried. Give network calls a timeout: one
`send` that hangs holds up all the mail behind it. A message can be sent twice if
the server stops in the middle of sending it. With `MAIL_SENDER` unset, mail is
written to `DATA_DIR/outbox/`.

## Calls

Bodies and replies are JSON. All but the first three need
`Authorization: Bearer <session>`. Times are ISO 8601 UTC; screens should show them
in the club's time zone, 24-hour. A refusal is `{"error": code, "message": text}`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | Same reply for members and strangers |
| `POST /login` `{token}` | anyone | |
| `POST /logout`, `POST /logout/all` | member | This device, or every device |
| `GET /me` | member | |
| `GET /members`, `POST /members` | organiser | Adding a removed address restores the record |
| `PATCH /members/{id}` | see notes | Organisers: `name`, `phone`, `email`, `organiser`, `hidden`. Members: own `name`, `phone` |
| `DELETE /members/{id}` | organiser | Switches off, keeps history |
| `POST /members/{id}/erase` | organiser | Also wipes name, email and phone |
| `GET /trips` (`?past=true`), `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places`; optional `meeting_point`, `description` |
| `PATCH /trips/{id}` | organiser | Any of those, or `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | Optional `reason` |
| `POST /trips/{id}/signup` | member | Optional `guest_name`; organisers may give `member_id` |
| `POST /trips/{id}/dropout` | member | Optional `guest_only: true`, `member_id` |
| `POST /trips/{id}/accept` | member | Takes a late free place; optional `member_id` |
| `GET /log`, `GET /mail/failures` | organiser | |

## The code

| File in `club/` | What is in it |
|---|---|
| `bookings.py` | Places, waiting list, guests, late offers: the main rules |
| `trips.py`, `members.py`, `auth.py` | The rest of the rules |
| `timed.py` | Reminders and other things the clock triggers |
| `mail.py`, `wording.py` | Templates, the mail queue, sending |
| `api.py`, `app.py` | HTTP routes, start-up and background threads |
| `db.py`, `config.py`, `clock.py` | Storage, settings, time |

Data is in `DATA_DIR/club.sqlite3`. Every change is one transaction, including the
emails it causes.
