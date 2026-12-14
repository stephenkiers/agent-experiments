# Walking club trips

Back end for trip sign-ups and waiting lists. Python 3.9+, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put it behind a web server that provides HTTPS.
`ORGANISER_EMAIL` is used on the very first start, to create the first organiser and as the club contact.
If a setting or environment variable is wrong, the server prints one line saying what and does not start.

## Checks

    pip install -r requirements-dev.txt   # once, ideally in a virtual environment
    ./check                               # lint, type check and tests

The tests alone need nothing installed: `python3 -m unittest discover -s tests`.

## Running it

- **Mail is not really sent yet.** Each email is written to `DATA_DIR/outbox/`. To use a mail service, write a
  class with `send(message_id, message)` that raises `club.errors.SendError` or `OSError` on failure (and sets
  a network timeout), then set
  `MAIL_SENDER=module:Class`. `message` has `to`, `subject`, `body`, `kind` and `reply_to` (a list; always present).
- **Problems** are printed and added to `DATA_DIR/errors.log` (rotated at 1 MB, three old copies kept). Each
  line and each error reply carries a request id. Nobody is alerted, so look at it and at
  `GET /mail/failures` now and then. `GET /health` can be watched by a monitor.
- **Backups:** copy the whole `DATA_DIR`, with the server stopped or using `sqlite3 data/club.db ".backup copy.db"`.
  It holds names, phone numbers and emails, so keep it private. Restoring an old copy loses later changes and
  may send some emails again.
- **Email wording** is in [`templates/`](templates/README.md).

## Settings: `DATA_DIR/config.json`

Created on first start. Changes apply straight away. An unreadable file, an unknown or repeated setting or a
bad value **stops the server from starting**. If the file is broken while the server is running, the last good
settings stay in force and the problem is logged, so check `errors.log` after editing. Omitted settings take
the defaults below.

| Setting | Default | |
|---|---|---|
| `timezone` | `Europe/London` | for all times shown to people |
| `club_contact` | the first organiser | replies go here for login emails and trips with no contacts; never empty |
| `site_url` | `https://club.example` | start of links in emails |
| `late_window_hours` | 24 | no automatic moving up this close to a trip |
| `reminder_days`, `reminder_hour` | 2, 9 | when the reminder goes |
| `guests_per_member` | 1 | |
| `login_link_days`, `session_days` | 7, 90 | |
| `login_links_per_hour` | 3 | per address |
| `mail_retry_hours` | 48 | then a failed email is given up |
| `log_retention_days` | 730 | older history is deleted |
| `mail_retention_days` | 365 | finished and given-up emails are deleted after this |

## API

JSON both ways. Errors are `{"error": "plain message", "request_id": "..."}`. Except for health and logging in, send
`Authorization: Bearer <session>`. [`CONTRACT.md`](CONTRACT.md) covers the core calls; in addition:

| Call | Who | Body / notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` |
| `POST /trips/{id}/dropout` | member | `guest_only: true` removes just the guest |
| `POST /trips/{id}/accept` | member | take a free place from the waiting list |
| (the three above) | organiser | `member_id` to act for someone; signup also takes `over_limit: true` |
| `POST /trips`, `PATCH /trips/{id}` | organiser | also `description`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | `reason` |
| `GET /trips?past=true` | member | include trips that have started |
| `GET /me` | member | your own record |
| `PATCH /members/{id}` | self / organiser | self: `name`, `phone`; organiser: also `email`, `organiser`, `unlisted` |
| `GET /members` | organiser | includes removed members (`active: false`) |
| `POST /logout` | member | `everywhere: true` for a lost phone (also cancels login links) |
| `GET /log`, `GET /mail/failures` | organiser | history; emails that have not gone |

Lists (`/trips`, `/members`, `/log`, `/mail/failures`) return at most 1000 items; use `?limit=` and `?offset=`
for more. For the log and failures, offset 0 is the newest page. A trip can have at most 20 contacts, and the
server answers at most 32 requests at once.

Trips also carry `description`, `starts_at_local`, `cancelled` and `your_booking`. Organisers also get
`contacts` and `waiting_count`.

## Rules worth knowing

The client's answers are in [`ANSWERS.md`](ANSWERS.md). Where they left a choice open, this is what was chosen:

**Places**
- Members can drop out any time before the start. Sign-up is open until the start. No limit on trips per member.
- In the late window a free place is kept for the waiting list: a newcomer joins the list (and may accept).
  If nobody waiting could use it (say only pairs are waiting for one place), a newcomer gets it.
- Only organisers can exceed the limit, and only by asking (`over_limit`).
- Organisers take up places like anyone else.

**Trips**
- A change of time, title or description is emailed to those going and waiting. A new time also means a new reminder.
- Once a trip starts its time and places are fixed. Cancelling cannot be undone.

**People and mail**
- Any organiser can do anything, but the last one cannot be removed or demoted.
- Re-adding a removed member's address restores their old record.
- `unlisted: true` hides a member from the list other members see. Guests show only as "+ guest".
- Members get an email confirming their own changes. None is sent when they are added to the club.
- A trip's contacts are told about drop-outs in the late window.
- A newer login link does not cancel older ones.

## Not built

For the committee to consider: bulk member import, erasing a removed member's personal details on request
(likely needed for data protection), emergency contacts or medical notes, restricted trips, payments,
attendance records, and text messages.

## Layout

`server.py` starts `club/`:

- web: `http.py` (environment and server), `app.py` (routes, timer)
- rules: `bookings.py`, `trips.py`, `members.py`, `auth.py`, `reminders.py`, `history.py`
- storage: `store/`, one module per kind of record; all the SQL is here
- shared: `models.py` (record types and enums), `fields.py` (request checking), `config.py`, `mail.py`,
  `clock.py`, `errors.py`, `logs.py`
