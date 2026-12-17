# Club trips service

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

Python 3.9 or later, standard library only. The API is in `CONTRACT.md`; what the
client decided is in `ANSWERS.md`.

## Running it

| Environment | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | required |
| `ORGANISER_EMAIL` | the first organiser; needed when there is no data yet |
| `AUTH` | `link` (default) or `header` (trust `X-Member-Email`; only behind the national login) |
| `MAIL_SENDER` | a Python module with `send(message)`; unset writes to `DATA_DIR/outbox/` |
| `IMPORT_FILE` | an export to load; used only while there is no data, ignored afterwards |

Optional settings in `DATA_DIR/config.json` (restart after a change). A bad or
misspelt one stops the server from starting, and the log says which.

| Setting | Default | Setting | Default |
|---|---|---|---|
| `timezone` | `"Europe/London"` | `login_link_days` | 7 |
| `late_window_hours` | 24 | `session_days` | 90 |
| `reminder_days` | 2 | `login_links_per_hour` | 3 |
| `reminder_hour` | 9 | `mail_retry_hours` | 24 |
| `guest_limit` | 1 (or 0) | `club_contact` | first organiser |

Email wording is in `templates/<kind>.txt` (restart after a change).

Everything is in `DATA_DIR/club.db`. The service makes no backups: copy
`DATA_DIR` regularly (with the server stopped, or use `sqlite3 club.db .backup`).

## Moving to another machine

1. An organiser saves the reply of `GET /export` to a file. Stop the old server,
   so that it and the new one do not both send mail.
2. Copy `config.json` into the new `DATA_DIR`, and the `templates/` folder. Neither
   is in the export.
3. Start with `IMPORT_FILE` set to the saved file and an empty `DATA_DIR`. The
   organisers are those in the file; `ORGANISER_EMAIL` is not added.

Members then log in again. Anything changed after the export was taken is not
carried over.

## Reminders

Everyone with a place is emailed once, `reminder_days` before the trip at
`reminder_hour` club time, or at once if they get the place later. A new start
time brings a new reminder. The rules are at the top of `club/reminders.py`.

## Code

| File in `club/` | What it does |
|---|---|
| `app.py` | start-up |
| `web.py` | routing, access, refusals; read its docstring before adding an endpoint |
| `api/` | the endpoints |
| `trips.py` | what a trip looks like in replies, who is booked, `reply_to` |
| `booking.py` | the booking and waiting-list rules, and their emails |
| `store.py` | database, schema and migrations |
| `reminders.py` | the reminder before a trip |
| `transfer.py` | export and import; add new tables here too |
| `auth.py` | sessions and identifying the caller |
| `jobs.py` | timed work: `jobs.schedule()` and `app.jobs.register()` |
| `mail.py`, `templates.py`, `outbox.py` | email: `app.mailer.queue()` |
| `actionlog.py` | the organiser log: `actionlog.record()` with every change |
| `clock.py` | always take the time from here (`request.now`), never `datetime.now()` |

Placeholders: `{name}` `{title}` `{starts_at}` `{status}` `{position}`
`{guest_name}` `{link}` `{dropout_instructions}`, and `{member_name}` in
`contact_notice`. `status` is a phrase that reads well in the sentence (for
`contact_notice`, something like "has dropped out").

## Trips

`GET /trips` is in start-time order; `?past=true` includes trips that have
started. A trip that has started or been cancelled cannot be edited or
cancelled. Each row of the `bookings` table is one member on one trip.

## Booking

`POST /trips/{id}/signup` (optionally `guest_name`), `/dropout`, `/accept` and
`DELETE /trips/{id}/guest`. Each replies with where the member now stands, so
repeats are harmless; organisers may pass `member_id`. The rules are described
at the top of `club/booking.py`. "offered" is not stored: it is worked out from
the free places and the time. To react when someone gets a place, add a function
to `app.on_place_given`.

## Logins and members

Besides the calls in `CONTRACT.md`: `POST /logout`, `POST /logout/all`,
`GET /members`, `PATCH /members/{id}`, `POST /members/{id}/erase`,
`GET`/`PATCH /members/me` and `GET /log`. Their shapes are in `ANSWERS.md`.

Members are switched off, never deleted. To react when someone is switched off
or stops being an organiser (freeing places, trip contacts), add a function to
`app.on_switched_off` or `app.on_demoted`.

The log stores member ids and shows each person's current address, or
"Former member" once they have been erased.
