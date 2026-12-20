# Walking club trip sign-up (back end)

Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` is only used on the first start. The server listens on 127.0.0.1, so
put a web server with HTTPS in front of it.

## Running it

- **Settings:** `DATA_DIR/config.json` (written on first start). Changes apply without a restart.
  A mistake stops the service from starting; a mistake made while running is logged and the
  previous settings stay.

  | Setting | Default | Meaning |
  |---|---|---|
  | `late_window_hours` | 24 | Inside this, a free place goes to whoever accepts first |
  | `signup_closes_hours` | 0 | Sign-ups and new guests are refused less than this long before the start; 0 leaves them open until then |
  | `claim_hours` | 24 | How long a lone place is held for someone with a guest |
  | `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
  | `timezone` | `Europe/London` | For every time in emails |
  | `club_contact` | `""` | Where replies go when no trip contact applies |

- **Email wording:** `templates/<kind>.txt`: a `Subject:` line, a blank line, then the body.
  `{member_name}` and, where they apply, `{trip_title}`, `{trip_time}`, `{description}`,
  `{guest_name}`, `{position}`, `{deadline}`, `{reason}` and `{link}` are filled in. A line whose
  placeholders are all empty is left out. A broken template is replaced by the original in
  `club/original_templates/` and noted in the error file.
- **Mail service:** without `MAIL_SENDER`, emails are written to `DATA_DIR/outbox/`. To use a
  real service set it to an importable module with `send(message)`. `message` has `to`,
  `subject`, `body`, `kind` and `reply_to`; raise an exception if it can't be sent, and use a
  timeout. Failures are retried for 24 hours and listed at `GET /mail/failures`.
- **Errors:** `DATA_DIR/errors.log`. Nothing alerts anyone if the service stops.
- **Backups:** none are made. Copy `DATA_DIR` daily (`club.db` safely: stop the server, or use
  `sqlite3 club.db ".backup copy.db"`). Restoring loses later changes and may resend emails.
- **Export and import:** `GET /export` (organisers only) replies with the members, trips,
  bookings and history as JSON. It holds names, emails and phone numbers, so keep it private.
  Start with `IMPORT_FILE=export.json` to load a saved export into an empty `DATA_DIR`; if the
  folder already has members or trips, the file is ignored. Logins, unsent emails, settings and
  templates are not included, so this does not replace the backups above.
- **Existing members:** `DATA_DIR=data python3 import_members.py members.csv`, with the header
  `name,email,phone`.

## Endpoints

`CONTRACT.md` has the main ones. Also: `POST /logout`, `POST /logout/all`, `GET /members`,
`PATCH /members/{id}`, `POST /members/{id}/erase`, `POST /trips/{id}/accept`,
`DELETE /trips/{id}/guest`,
`POST /trips/{id}/reopen` (organisers; puts a cancelled trip that hasn't started back on, with the same
bookings, and emails those booked),
`POST /trips/{id}/copy` (organisers; `{"starts_at"}` for a new, empty trip with the same title,
places, description, meeting point, waiting list limit and contacts), `GET /trips?past=true`,
`GET /me/trips` (your own bookings on trips still to come),
`GET /stats` (organisers; `members`, and for trips not started or cancelled: `upcoming_trips`, `places`,
`places_taken` including guests, and `waiting` bookings, where a member with a guest is one), `GET /log`, `GET /mail/failures`, `GET /export`.
Trips also take an optional `meeting_point` (one line, up to 200 characters; `""` clears it).
Trips also take an optional `reserve_limit`: the most bookings the waiting list may hold (a member with a
guest is one), from 0 to 100000, or `null` (the default) for no limit. It can't be changed once the trip has started.
`PATCH /members/{id}` (organisers) corrects `name`, `email` or `phone`, and sets `organiser`. After a change of
address, earlier login links stop working and unsent mail goes to the new address; anyone already logged in stays so.
Refusals are `{"message": "..."}`, written to be shown to members.

## Code

| File | What is in it |
|---|---|
| `club/booking.py` | Places, waiting list, offers and reminders: the club's rules |
| `club/trips.py` | Organisers' trip changes and who sees what |
| `club/members.py` | Members and logging in |
| `club/mail.py` | Templates, the mail queue and retries |
| `club/web.py` | Routes and permissions |
| `club/transfer.py` | Export and import |
| `club/app.py`, `db.py`, `config.py`, `common.py` | Timer, storage, settings, clock |

Tests: `python3 -m unittest discover tests`

The choices behind the rules are recorded in `ANSWERS.md`.
