# Walking club trip service

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Python 3.9 or later, standard library only. See `REQUEST.md`, `CONTRACT.md` and
`ANSWERS.md` for what it has to do.

## Settings

Environment: `PORT`, `DATA_DIR`, `ORGANISER_EMAIL` (needed on the first start),
`AUTH` (`link`, the default, or `header`), `MAIL_SENDER` (a module with
`send(message)`; unset writes to `DATA_DIR/outbox/`), `IMPORT_FILE` (an export
to start from; see below).

`DATA_DIR/config.json` is optional; the settings and defaults are the `Config`
class in `club/config.py`. An unknown or invalid setting stops the server.

Email wording is in `templates/`. Restart after changing settings or wording.

## Layout

| File | What is in it |
|---|---|
| `club/app.py` | start-up and wiring |
| `club/web.py` | HTTP, JSON, routing, access checks |
| `club/routes.py` | the endpoints |
| `club/errors.py` | refusal codes and statuses |
| `club/auth.py`, `club/members.py` | sessions, identity, addresses |
| `club/login_api.py`, `club/member_api.py` | logging in and out; managing members |
| `club/trips.py`, `club/trip_api.py` | trips, contacts, who fits or is offered, what a trip reply shows; the trip endpoints |
| `club/booking.py` | sign-up, drop-out, accept, guests and the waiting-list rules |
| `club/actionlog.py` | the organiser log (`GET /log`) |
| `club/db.py` | SQLite, transactions, schema migrations |
| `club/clock.py` | current time (`now.txt`), club-time formatting |
| `club/mail.py`, `club/outbox.py`, `club/templates.py` | email |
| `club/scheduler.py` | timed work |
| `club/reminders.py` | the reminder before each trip; withdrawing unsent mail |
| `club/transfer.py` | `GET /export` and loading `IMPORT_FILE` |

## Adding things

- **Endpoint:** write `handler(request)` and `router.add(...)` it in `routes.py`.
  Change data inside `with request.app.db.transaction() as conn:`.
- **Email:** `request.app.mailer.queue(conn, ...)` in that same transaction.
- **Log an action:** `actionlog.record(conn, now, ...)`, in the same transaction.
- **A member leaving or being demoted:** append to `app.on_switched_off` or
  `app.on_demoted` (see `app.py`).
- **Trip mail:** pass `reply_to=trips.reply_to(conn, config, trip_id)`.
- **Timed job:** `app.scheduler.add(job)` in `App.__init__`; see `scheduler.py`.
- **Table or column:** append to `MIGRATIONS` in `db.py`.

## Tests

    python3 -m unittest discover -s tests

The tests that start a real server are skipped where local ports cannot be opened.

## Moving to another machine

1. As an organiser, save the reply of `GET /export` to a file. Stop using the old
   server from then on.
2. Copy `config.json` into the new `DATA_DIR`, and copy `templates/` and the
   environment settings. None of these are in the export.
3. Start the new server with `IMPORT_FILE=/path/to/export.json`. It loads only
   into an empty server, and otherwise ignores the file.

Members log in again. Imported mail failures are listed but never sent. A new
table or field must be added to both halves of `club/transfer.py`.

## Running it

The service makes no backups: copy `DATA_DIR` regularly (stop the server first,
so the database files are consistent). Errors go to standard error.
