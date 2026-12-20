# Walking club trip sign-up (back end)

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

Python 3.11+ and nothing else. `ORGANISER_EMAIL` is only needed on the first start. That organiser is named "Organiser" until
renamed with `PATCH /members/{id}`.

## Where things are

| Path | What it holds |
|---|---|
| `club/api.py` | every endpoint and who may call it |
| `club/bookings.py` | places, guests, waiting list, the late window |
| `club/trips.py`, `members.py`, `auth.py` | trips, members, logging in |
| `club/timed.py` | reminders and other work driven by the clock |
| `club/mail.py`, `outbox.py`, `notices.py` | the mail queue, the default sender, trip emails |
| `templates/` | the wording of each email |

Data lives in `DATA_DIR`: `club.db` (SQLite), `config.json`, `outbox/` and `server.log`.
**Nothing is backed up by the service**; copy `DATA_DIR` if you want backups.

## Settings: `DATA_DIR/config.json`

Created on first start. Changes need a restart. A mistake stops the service with a message.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | times in emails |
| `club_contact` | first organiser | where replies go if a trip has no contacts |
| `late_window_hours` | 24 | freed places are offered, not given, this close to a trip |
| `signup_closes_hours` | 0 | sign-ups close this many hours before the start; 0 leaves them open until it |
| `reminder_days`, `reminder_hour` | 2, 9 | when the reminder goes, club time |
| `guest_limit` | 1 | 0 or 1 guests per member |
| `login_link_days`, `session_days` | 7, 90 | how long links and logins last |
| `login_links_per_hour` | 3 | per email address |
| `mail_retry_minutes`, `mail_retry_hours` | 5, 24 | retrying failed mail |

## Rewording emails

Edit the files in `templates/`; the next email uses the new words. Line 1 is `Subject: ...`,
line 2 is blank. Keep the `{placeholders}` as they are (`login.txt` must keep `{link}`).
A broken file is noted in `server.log` and the original wording is sent.

## Using a real mail service

Set `MAIL_SENDER` to an importable module with `send(message)`. `message` is a dict with
`to`, `subject`, `body`, `kind` and, for trip mail, `reply_to` (a list). Raise an exception if
it cannot be sent: it is retried and listed at `GET /mail/failures`. Give network calls a
timeout, because mail is sent one message at a time.

## Rules worth knowing

- First come, first served. A pair that does not fit is passed over but keeps its spot.
- In the late window everyone waiting is emailed and the first to accept wins. A member with
  a guest who accepts a single place goes alone.
- Reducing places never removes anyone.
- A trip may have a `reserve_limit`: the most bookings its waiting list takes (a member and
  guest are one). 0 means no waiting list, `null` (the default) no limit. It applies to
  organisers adding people too, and lowering it removes nobody.
- Once sign-ups close, nobody new can sign up or add a guest, organisers included. Dropping
  out, accepting an offer, moving up the waiting list and renaming a guest still work.
- Members are switched off, not deleted. Adding the same address again switches them back on.
- Removed members cannot be edited, and their address cannot be given to someone else.
- Changing a member's address cancels links sent to the old one. Existing logins carry on.

## Extra endpoints beyond CONTRACT.md

`POST /logout`, `POST /logout/all`, `GET /members`, `PATCH /members/{id}`,
`POST /trips/{id}/accept`, `POST /trips/{id}/copy` (organisers; `{"starts_at"}`), `POST /trips/{id}/reopen` (organisers; puts a
cancelled trip back on, bookings and all, if it has not started), `DELETE /trips/{id}/guest`, `GET /trips?past=true`, `GET /me/trips` (the caller's own
upcoming bookings), `GET /log`,
`GET /export` (organisers; every trip's details, not members or bookings),
`GET /mail/failures`,
`GET /stats` (organisers; members, and totals for trips still to come). Organisers may pass `member_id` to sign-up, drop-out, accept and
guest removal.
