# Walking club trips: back end

Members sign up for trips, drop out, and queue on a waiting list when a trip is
full. Organisers manage members and trips. JSON over HTTP; no screens.

## Running it

Python standard library only (tested on 3.14; written for 3.9 or later), on
Linux or macOS.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

| Setting | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1 only |
| `DATA_DIR` | Where everything is kept; created if missing |
| `ORGANISER_EMAIL` | The first organiser. Created the first time the address is seen |

The service only listens locally, so to put it online run it behind a web server
that provides HTTPS.

**Email is not sent.** Each message is written to `DATA_DIR/outbox/` as a JSON
file (`to`, `subject`, `body`, `kind`, and `reply_to` if a contact is set).
Something else must deliver and then delete those files.

**Privacy.** Everything under `DATA_DIR` is readable only by the account that
runs the service, so whatever delivers the mail must run as that account.

## Club settings

Optional, in `DATA_DIR/config.json`, read at startup (restart after editing).
**Confirm the timezone when setting up.**

```json
{
  "timezone": "Europe/London",
  "club_name": "The walking club",
  "contact_email": "hello@example.org",
  "login_url": "https://club.example/login",
  "reminder_days": 2,
  "reminder_hour": 9,
  "late_window_hours": 24,
  "backup_hours": 24,
  "backup_keep": 14,
  "backup_dir": "/mnt/other-disk/club-backups",
  "emails": {"booked": {"subject": "See you there: {title}", "body": "Hi {name}!"}}
}
```

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's local time, used in every email. An unknown name is logged and the default used |
| `club_name` | `The walking club` | Signs every email |
| `contact_email` | none | Shown in every email and set as `reply_to` |
| `login_url` | `https://club.example/login` | The screens' login page, used in login links |
| `reminder_days`, `reminder_hour` | 2, 9 | When reminders go, in club time |
| `late_window_hours` | 24 | How close to the start a free place must be accepted |
| `backup_hours`, `backup_keep` | 24, 14 | How often to back up, and how many to keep |
| `backup_dir` | `DATA_DIR/backups` | Where backups go |
| `emails` | built in | Replacement subject and opening for any email |

`emails` can reword: `login`, `welcome`, `membership-removed`, `booked`,
`waiting`, `promoted`, `demoted`, `place-available`, `dropout`, `trip-changed`,
`trip-cancelled`, `trip-reinstated`, `reminder`, `organiser-notice`. They may use
`{club}`, `{name}` (the reader) and `{title}` (the trip). Links, trip details and
organisers' messages are added after your wording.

## Backups and restoring

The database is copied to `backup_dir` once a day. **By default that is on the
same disk, which a disk fault would take too:** point `backup_dir` somewhere else,
or copy the folder to another machine regularly. `config.json` and the outbox are
not included.

To restore, stop the server, then:

    DATA_DIR=./data python3 restore.py ./data/backups/club-....sqlite3

- Anything done after the backup was taken is lost.
- Old emails are not sent again: queued ones are dropped, and reminders already
  due are treated as sent. Delivering what is still in the outbox is safe.
- Everyone has to ask for a new login link.
- The replaced database is kept as `DATA_DIR/replaced-*.sqlite3`.

## Updating

Stop the server, replace the code and start it. The database upgrades itself,
keeping members, trips and waiting lists; a copy from before is left as
`club.sqlite3.before-upgrade-*`.

To change the schema, **add** an entry to `MIGRATIONS` in `club/database.py`.
Never edit one that has been released.

## API

`CONTRACT.md` defines the basic calls. Everything except `/health`,
`/login/request` and `/login` needs `Authorization: Bearer <session>`.
Refusals are a 4xx status with `{"error": "..."}`.

Additions to the contract:

| Call | Who | Notes |
|---|---|---|
| `POST /logout`, `POST /logout/everywhere` | member | This session, or every session and login link |
| `POST /members/{id}/logout` | organiser | Logs that member out everywhere |
| `GET /members` | organiser | Current members |
| `PATCH /members/{id}` | organiser; self for `phone` | `name`, `email`, `phone`, `organiser` |
| `POST /members/import` | organiser | `{"members": [{"email","name","phone","organiser"}]}`, up to 1000. Replies `added` and `failed`, each with the entry's `index` |
| `GET /trips?when=` | member | `upcoming` (default), `past` (newest first) or `cancelled` (not yet due) |
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list; 409 if it has gone |
| `POST /trips/{id}/reinstate` | organiser | Undo a cancellation; optional `message` |
| `POST /trips/{id}/members/{member_id}` | organiser | Sign someone up. `{"restore": true}` gives back the sign-up position they had before leaving |
| `POST /trips/{id}/members/{member_id}/accept` | organiser | Accept a free place for them |
| `DELETE /trips/{id}/members/{member_id}` | organiser | Take them off |
| `GET /history` | organiser | Who did what, newest first, 500 at a time. Filter with `trip_id`, `member_id`; page with `before` |

Trips also take and return `meeting_point`, `leader`, `distance`, `difficulty`,
`back_by`, `what_to_bring` and `description`, all optional text, and return
`cancelled`, `your_status` (`"going"`, `"waiting"` or null) and `your_position`.
`PATCH /trips/{id}` and cancel accept a `message` to include in the emails.

## Club rules

**Places**
- There is no cut-off for signing up or dropping out before the start.
- Until the last 24 hours, a free place goes to whoever is first in sign-up order.
- In the last 24 hours, everyone waiting is emailed and the first to accept gets
  it. Someone signing up then gets a free place only if nobody is waiting.
- If places are reduced, the latest to sign up move to the waiting list.
- A started trip cannot be changed. A cancelled one can only be reinstated.
- Restoring someone's position never takes a place back from whoever now has it.

**Members**
- Removing a member switches them off. Past trips still show them as they were.
- There is always at least one organiser.
- Changing someone's email ends their sessions and login links.

**Email**
- A new start time, meeting point, distance, difficulty, return time or kit list
  is announced. Title, leader and description changes are not, unless the
  organiser adds a `message`.
- Organisers are told when someone with a place drops out, and when someone joins
  or accepts in the last 24 hours. Whoever made the change is not emailed about it.
- Reminders go to those with a place. Someone who gets a place, or whose trip
  moves, after the reminder time gets one email that does both jobs.

**Logging in**
- A login link works for 7 days, any number of times. A session lasts 90 days.
- Each address can be sent 3 links an hour. Further requests get the same reply
  and send nothing.

## Code

| File | Contents |
|---|---|
| `server.py`, `restore.py` | The two commands |
| `club/web.py` | Routes, permissions, JSON |
| `club/trips.py` | Trips, waiting lists, reminders |
| `club/accounts.py` | Members and logging in |
| `club/messages.py`, `club/mail.py` | Email wording; the outbox |
| `club/database.py` | Schema, upgrades, transactions |
| `club/history.py`, `club/backup.py` | Audit history; backups |
| `club/config.py`, `club/app.py`, `club/files.py` | Settings, wiring and timer, permissions |
| `club/clock.py`, `club/validation.py`, `club/errors.py` | Helpers |

Every request, and each run of the timer, runs one at a time against the
database, so two people can never get the same last place.

## Tests

    python3 -m unittest discover tests

They start real servers on spare local ports. To move the server's clock by
hand, write a time such as `2027-05-01T08:00:00Z` to `DATA_DIR/now.txt`.
