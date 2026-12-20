# Walking club trips

Back end for trip sign-ups. Python 3, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

`ORGANISER_EMAIL` is only used on the very first start. That organiser is named "Organiser"
until changed with `PATCH /members/{id}`.

## Running it

- **Settings:** `DATA_DIR/config.json`, created on first start. Restart after changing it.
  `club_contact` left empty means the first organiser's address.
  `signup_closes_hours` (default 0: open until the start) closes sign-ups that many hours before
  a trip, for organisers too, and stops new guests being added. Dropping out, accepting an offered
  place and the waiting list carry on as usual.
- **Moving or restoring:** save the reply of `GET /export`, then start with an empty `DATA_DIR`
  and `IMPORT_FILE=<that file>`. Logins and unsent mail are not included. The file holds
  members' personal details.
- **Email wording:** `templates/<kind>.txt`: a `Subject:` line, a blank line, the message.
  Changes apply to the next email. A broken file is replaced by the original wording and noted
  in `DATA_DIR/server.log`.
- **Sending real mail:** set `MAIL_SENDER` to an importable module with `send(message)`, where
  `message` has `to`, `subject`, `body`, `kind` and `reply_to` (a list). Raise an exception if
  it fails, and give network calls a timeout: mail is sent one message at a time.
  Unset, mail is written to `DATA_DIR/outbox/`.
- **Failures:** errors are in `DATA_DIR/server.log`; unsent mail is at `GET /mail/failures`.
  Nothing alerts anyone if the service stops.
- **Backups:** the service makes none. Back up `DATA_DIR`.

## Calls beyond CONTRACT.md

| Call | Who | Notes |
|---|---|---|
| `POST /logout`, `POST /logout/all` | anyone logged in | this session, or all of them |
| `GET /members`, `PATCH /members/{id}` | organiser | `name`, `email`, `phone`, `organiser`; 404 for a removed member. A new address cancels old login links; people already logged in stay so |
| `POST /trips/{id}/accept` | member | take a place offered in the last hours |
| `DELETE /trips/{id}/guest` | member | |
| `POST /trips/{id}/copy` with `starts_at` | organiser | new trip with the same title, places, meeting point and contacts; nobody booked |
| `POST /trips/{id}/reopen` | organiser | put a cancelled trip back on with its bookings; 409 once its start time has passed |
| `GET /me/trips` | anyone logged in | the caller's trips not yet started or cancelled, soonest first; `position` if not `going` |
| `GET /trips?past=true` | anyone logged in | include past trips |
| `PATCH /trips/{id}` with `contacts` | organiser | full list of organiser ids |
| `GET /log`, `GET /mail/failures` | organiser | |
| `GET /stats` | organiser | `members` (not removed ones); over trips not started or cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings, so a member and guest count once) |
| `GET /export` | organiser | members, trips, bookings and history, for `IMPORT_FILE` |
| `reserve_limit` on `POST` and `PATCH /trips` | organiser | most bookings that may wait; 0 for no waiting list, `null` (default) for no limit |

Organisers can add `member_id` to sign-up, drop-out, accept and guest calls to act for someone.

## The code

| File | What it holds |
|---|---|
| `club/trips.py` | booking, waiting list, guest and reminder rules |
| `club/accounts.py` | members, login links, sessions |
| `club/mail.py` | templates, mail queue, retries |
| `club/app.py`, `club/http.py` | routes, timer, HTTP |
| `club/backup.py` | export and import |
| `club/db.py`, `config.py`, `clock.py`, `history.py`, `errors.py` | storage and small parts |

Tests drive `App.handle` directly, so they need no open port.
