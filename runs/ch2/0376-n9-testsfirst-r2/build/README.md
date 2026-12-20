# Walking club trips: back end

Members sign up for trips, drop out and queue; organisers run trips. Python 3.11+, no packages.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` is only used on the very first start. `GET /health` answers once it is ready.

Nothing alerts anyone if it stops: check it is up, and read `DATA_DIR/error.log`. It makes no
backups; copy `DATA_DIR` yourself. After restoring an old copy, recent sign-ups are lost and some
emails may go out again.

## Things you can change without a programmer

* **Numbers**: `DATA_DIR/config.json`, created on first start. Restart after editing. A mistake
  stops the server from starting and it says why.
* **Closing sign-ups**: `signup_closes_hours` in that file (0 or more, part hours allowed; 0, the
  default, means open until the start). Closer to the start than that, new sign-ups, joining the
  waiting list and adding a guest are refused (409 `signups_closed`), for organisers too. Dropping
  out and accepting an offered place still work.
* **Wording**: one file per kind of email in `templates/`. First line `Subject: ...`, a blank line,
  the message. Takes effect on the next email. A broken file means the standard wording is sent and
  the problem is logged. Placeholders: `$name` `$trip_title` `$starts_at` `$old_starts_at`
  `$meeting_point` `$link` `$position` `$reason` `$member_name` `$news`. Write `$$` for a dollar.
  (`TEMPLATES_DIR` points elsewhere if wanted.)
* **Mail service**: by default mail is written to `DATA_DIR/outbox/`. Set `MAIL_SENDER` to an
  importable module with `send(message)`; `message` has `to`, `subject`, `body`, `kind`,
  `reply_to`. It should raise if it fails, and have its own network timeout.

## API beyond CONTRACT.md

| Call | Notes |
|---|---|
| `POST /logout`, `POST /logout/all` | this device, or every device |
| `GET /me` | your own details |
| `GET /me/trips` | upcoming trips you are booked or waiting on, soonest first, with your `status` and, unless going, `position` |
| `GET /members`, `PATCH /members/{id}` | members may change only their own `name` and `phone`; organisers also `email`, `organiser`, `hidden`. A removed member is 404. A new address ends login links sent to the old one |
| `POST /members/{id}/erase` | remove and wipe personal details (emails already sent stay in the outbox) |
| `POST /trips/{id}/signup` | `guest_name`; organisers may pass `member_id` |
| `POST /trips/{id}/dropout` | `guest_only: true` removes just the guest |
| `POST /trips/{id}/accept` | take a place offered late on |
| `PATCH /trips/{id}` | also `meeting_point`, `description`, `contacts` (organiser ids) |
| `POST /trips`, `PATCH /trips/{id}` | `reserve_limit`: most bookings on the waiting list, 0 or more; `null` (default) is no limit. A sign-up that would have to wait on a full list is refused (409 `waiting_list_full`) |
| `POST /trips`, `PATCH /trips/{id}` | `meeting_point`: one line, up to 200 characters; `""` clears it |
| `POST /trips/{id}/cancel` | optional `reason` |
| `POST /trips/{id}/reopen` | organisers; put a cancelled trip that has not started back on, with its bookings. Anyone removed from the club in the meantime stays off. 409 `trip_started` after the start |
| `POST /trips/{id}/copy` | organisers; `starts_at`. New empty trip with the same title, places, meeting point, description and contacts |
| `GET /trips?past=true` | include past trips |
| `GET /log`, `GET /mail/failures` | organisers |
| `GET /stats` | organisers; `members` (not removed, organisers included), and for trips not started or cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings, so a member and guest count once) |

Every trip includes `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position`
while waiting and `guest_name` if you have a guest. Refusals are `{"error", "message"}`.

## Finding your way round

| File | What is in it |
|---|---|
| `server.py` | HTTP |
| `club/app.py` | routes, start-up, the timer |
| `club/bookings.py` | **who gets a place** (`settle`), reminders, the empty-place alert |
| `club/trips.py`, `members.py`, `accounts.py` | the rest of the API |
| `club/mail.py` | queue, retries, senders, templates |
| `club/db.py` | tables (SQLite, `DATA_DIR/club.db`) |

Why the rules are what they are: `ANSWERS.md`.

## Tests

    python3 -m unittest discover tests

They start the real server and talk HTTP. Where opening a port is forbidden they call the
application directly instead, and say so.
