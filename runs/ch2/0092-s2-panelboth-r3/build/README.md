# Walking club trips

The back end for trip sign-ups: members, trips with limited places, waiting lists, emails and
reminders. Screens are built separately and talk to it in JSON over HTTP. Python 3 (3.11 or
later), standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
```

It listens on 127.0.0.1 only. **Whoever hosts it must provide** HTTPS (a web server in front),
restarting it if it stops, noticing when it is down (`GET /health`), and backups.

## Settings

Environment:

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. All data is kept under `DATA_DIR`. |
| `ORGANISER_EMAIL` | The first organiser. Needed the first time the server starts. |
| `MAIL_SENDER` | A Python module with `send(message)`. Default `club.outbox`. See below. |
| `AUTH` | `link` (default, emailed links) or `header` (trust `X-Member-Email`). |
| `IMPORT_FILE` | An export file to load into a new, empty `DATA_DIR`. |

`AUTH=header` believes whatever the header says. Use it **only** where the national
association's login system is the sole way to reach the server, and it overwrites any
`X-Member-Email` sent by the browser.

`DATA_DIR/config.json` (every entry optional; restart after changing it):

```json
{
  "late_window_hours": 24,
  "reminder_days": 2,
  "reminder_hour": 9,
  "empty_place_alert_hours": 6,
  "timezone": "Europe/London",
  "club_contact": "secretary@example.org"
}
```

## Email wording

Each kind of email has a file in `templates/`. The first line is `Subject: ...`, then a blank
line, then the message. Edits apply to the next email, with no restart. Write a real dollar sign
as `$$`. If a file is missing or broken, the standard wording (in `club/wording.py`) is sent
instead and a warning is logged.

| File | Sent when | Can use, besides `$name` |
|---|---|---|
| `login` | a link is asked for | `$link` (required) |
| `signup`, `promoted` | someone has a place; someone moves up or accepts | trip, `$guest_name`, `$how_to_drop_out` |
| `waiting` | someone is on the waiting list | trip, `$guest_name`, `$position`, `$how_to_drop_out` |
| `place_free` | late on, a place can be accepted | trip, `$guest_name`, `$position` |
| `reminder` | before the trip | trip, `$guest_name`, `$how_to_drop_out` (required) |
| `dropout`, `trip_cancelled` | off a trip; trip cancelled | trip |
| `trip_changed` | new title or time | trip, `$old_title`, `$old_time`, `$how_to_drop_out` |
| `organiser_alert` | to contacts: late drop-out or offer | trip, `$member_name` |
| `empty_place` | to contacts: place still empty near the start | trip |

"trip" means `$trip_title` and `$trip_time`. `$guest_name` reads `none` when there is no guest.

## Moving to a real mail service

Write a module with `send(message)` and set `MAIL_SENDER` to its name (it must be importable,
for example a file beside `server.py`). `message` has `id`, `to`, `subject`, `body`, `kind` and,
on trip mail, `reply_to` (a list). Raise an exception if it was not accepted and set a network
timeout: emails are sent one at a time. Failed mail is retried for 24 hours and listed at
`GET /mail/failures`. Nobody is alerted, so organisers need to look.

## The rules, briefly

- First come, first served. A member may bring one guest, who takes a place; they go or wait
  together. Someone whose pair doesn't fit is passed over but keeps their spot.
- In the last 24 hours nothing is handed out automatically. Everyone waiting is emailed and the
  first to `accept` gets it. An organiser can give it to a waiting member by signing them up
  (for someone not yet waiting: sign up once to join the list, again to give them the place).
- Reducing `places` removes nobody. Nothing can be changed once a trip has started.
- Removed members are switched off, not deleted. Adding the same address switches them back on.

## API

Every call except `/health` and the two login calls needs `Authorization: Bearer <session>`.
Times are UTC (`2027-05-01T08:00:00Z`). A refusal is `{"error": code, "message": plain English}`
with status 400, 401, 403, 404 or 409.

| Call | Who | Body |
|---|---|---|
| `POST /login/request`, `POST /login` | anyone | `{email}`, `{token}` |
| `POST /logout`, `POST /logout/all` | member | |
| `GET /members` | organiser | |
| `POST /members`, `PATCH /members/{id}` | organiser | `email, name, phone, organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` (`?past=true` for past ones too), `GET /trips/{id}` | member | |
| `POST /trips`, `PATCH /trips/{id}` | organiser | `title, starts_at, places`; `PATCH` also `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `guest_name?`, `member_id?` (organisers) |
| `POST /trips/{id}/accept` | member | `member_id?` |
| `POST /trips/{id}/dropout` | member | `guest_only?`, `member_id?` |
| `GET /log`, `GET /mail/failures`, `GET /export` | organiser | |

## Moving or leaving

`GET /export` gives members, trips, bookings and waiting order, the log and unsent mail as one
JSON file. It holds personal details, so look after it. Also copy `config.json`, `templates/` and
any mail module, which are not in it. Start the new server with an empty `DATA_DIR` and
`IMPORT_FILE=export.json`; everyone logs in again. `ORGANISER_EMAIL` is made an organiser there
if they aren't one. Stop the old server, or both will send reminders.

For backups, stop the server and copy the whole of `DATA_DIR` (the database is `club.db`, plus
its `-wal` file while running).

## Working on the code

| File | What is in it |
|---|---|
| `club/bookings.py` | **The rules** for places, waiting lists and reminders |
| `club/trips.py`, `club/members.py` | Managing trips and members, and who may see what |
| `club/api.py` | The endpoints |
| `club/auth.py` | Login links, sessions and the header method |
| `club/mailer.py`, `notices.py`, `wording.py`, `outbox.py` | Email |
| `club/scheduler.py` | Timed work |
| `club/store.py` | The database tables |
| `club/transfer.py` | Export and import (**add new columns here too**) |

Tests: `python3 -m unittest discover -s tests` (they start real servers on local ports).
