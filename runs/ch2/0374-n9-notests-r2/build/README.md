# Walking club trips

The back end for trip sign-ups: members, trips, waiting lists and email. Python 3.9 or later,
standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used on the first start, to create the first organiser.

## Running it

- **Settings**: `DATA_DIR/config.json`, created on first start. Restart after editing. A mistake
  in it stops the service starting, with the reason.
- **Closing sign-ups early**: `signup_closes_hours` (default 0, open until the start). Less than
  that many hours before a trip, new sign-ups, new waiting-list places and added guests are
  refused, for organisers too. Dropping out and accepting an offered place still work.
- **Email wording**: `templates/<kind>.txt`. First line `Subject: ...`, then a blank line, then the
  body. Changes apply at once. A broken file is replaced by the standard wording and noted in the log.
  Placeholders: `$name $trip_title $starts_at $old_starts_at $meeting_point $link $position
  $reason $member_name $news`. Write `$$` for a dollar sign.
- **Sending real email**: set `MAIL_SENDER` to an importable Python module with `send(message)`.
  `message` has `to`, `subject`, `body`, `kind` and `reply_to`. It must raise an exception on
  failure, and should use a time limit so that it cannot hang. Unset, mail goes to `DATA_DIR/outbox/`.
- **Watching it**: nothing alerts you if it stops. Check `GET /health`, read `DATA_DIR/error.log`,
  and have an organiser check `GET /mail/failures`.
- **Backups**: it makes none. Back up `DATA_DIR`. Restoring an old copy loses later sign-ups and
  may send some emails again.

## Calls

JSON in and out. After logging in, send `Authorization: Bearer <session>`. Refusals are
`{"error": code, "message": text}`. **O** means organisers only.

| Call | Notes |
|---|---|
| `GET /health` | |
| `POST /login/request` `{email}` | Same reply for members and strangers |
| `POST /login` `{token}` | |
| `POST /logout`, `POST /logout/all` | This device, or everywhere |
| `GET /me` | |
| `GET /me/trips` | Your bookings on trips not yet started or cancelled, soonest first |
| `GET /members` **O**, `POST /members` **O** | |
| `PATCH /members/{id}` | Members: own `name`, `phone`. Organisers: also `email`, `organiser`, `hidden`. A removed member can't be changed (404). A new address ends old login links |
| `DELETE /members/{id}` **O** | Switches off; history is kept |
| `POST /members/{id}/erase` **O** | Also wipes name, email and phone |
| `GET /trips` (`?past=true`), `GET /trips/{id}` | |
| `POST /trips` **O**, `PATCH /trips/{id}` **O** | `title`, `starts_at`, `places`, `meeting_point`, `description`, `reserve_limit`; PATCH also `contacts`. `reserve_limit` is the most bookings the waiting list takes: 0 for no list, `null` (the default) for no limit. Lowering it removes nobody. `meeting_point` is one line, up to 200 characters; `""` clears it |
| `POST /trips/{id}/copy` **O** | `{"starts_at"}`. New trip with the same title, places, meeting point, description, contacts and `reserve_limit`; nobody booked |
| `POST /trips/{id}/cancel` **O** | Optional `reason` |
| `POST /trips/{id}/reopen` **O** | Puts a cancelled trip back on with its bookings (except removed members') and emails them. 409 once the start time has passed; no effect if not cancelled |
| `POST /trips/{id}/signup` | Optional `guest_name`; organisers may give `member_id` |
| `POST /trips/{id}/dropout` | Optional `guest_only`, `member_id` |
| `POST /trips/{id}/accept` | Takes a late free place; optional `member_id` |
| `GET /stats` **O** | `members` (not removed ones); for trips not started or cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings) |
| `GET /log` **O**, `GET /mail/failures` **O** | |

## The code

| File in `clubtrips/` | What is in it |
|---|---|
| `bookings.py` | The rules for places, the waiting list, late offers and reminders |
| `trips.py`, `members.py` | Trips; the membership list and logging in |
| `api.py` | The HTTP calls and who may make them |
| `mail.py`, `wording.py` | Sending with retries; standard wording |
| `db.py`, `config.py`, `clock.py`, `errors.py`, `main.py` | Plumbing |

Data is one SQLite file, `DATA_DIR/club.db`. Times are stored and returned in UTC, and written in
emails in the club's time zone.
