# Walking club trips

The back end for trip sign-ups: members, trips, waiting lists, login links and
email. Python 3, standard library only (SQLite for storage); tested on 3.14.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=secretary@example.org python3 server.py

`ORGANISER_EMAIL` is only used on the very first start, to create the first
organiser (named "Organiser"; change it with `PATCH /members/{id}`).
`GET /health` answers 200 when the server is up. Errors go to the server's
output; nobody is emailed about them.

It listens on 127.0.0.1 only. Put a web server with HTTPS in front of it.

## Settings: `DATA_DIR/config.json`

Written with these defaults on first start. Edits apply without a restart. If an
edit is invalid, the previous settings stay in use and the error is logged.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Used for every time in emails |
| `late_window_hours` | 24 | Within this, a freed place goes to the first to accept |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder is sent |
| `guests_per_trip` | 1 | Guests one member may bring |
| `login_link_days` | 7 | How long a login link works |
| `login_links_per_hour` | 3 | Per address |
| `session_days` | 90 | How long someone stays logged in |
| `mail_retry_hours` | 24 | How long a failed email is retried |
| `club_contact` | (first organiser) | Gets replies when a trip has no contacts |

## Email

Messages are written to `DATA_DIR/outbox/`. The wording is in `templates/`, one
file per kind: the first line is the subject, and `$title`, `$name` and so on are
filled in. Keep the names starting with `$`; write `$$` for a dollar sign.

To use a real mail service, add a sender in `club/senders.py` and set
`MAIL_SENDER` (environment variable, or a key in `config.json`). Restart after
changing it.

## Rules

- First come, first served. A member with a guest is one booking: both go or both
  wait. If only one place is free, they are passed over but keep their position.
- A freed place goes to the waiting list automatically, except in the last 24
  hours, when everyone waiting is emailed and the first to accept gets it.
  During that time a place is only given to someone not on the list if nobody
  waiting could use it.
- Cutting a trip's places never removes anyone.
- Nothing about a trip can change once it has started or been cancelled.
- Removed members are switched off, not deleted. Adding the same address again
  restores the record. "Erase" wipes name, email, phone and guest names.

## API

`CONTRACT.md` lists the main calls. All but health and login need
`Authorization: Bearer <session>`. Refusals are `{"error": "plain message"}`.
These are extra:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `GET /members` | organiser | Includes removed members (`active: false`) |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser` |
| `POST /members/{id}/erase` | organiser | Only after `DELETE` |
| `GET /log` | organiser | History; filter with `?trip_id=` or `?member_id=` |
| `GET /mail/failures` | organiser | Mail not yet delivered; `gave_up` if abandoned |
| `POST /logout`, `POST /logout/all` | member | This device, or all of them and any unused links |

- `signup`, `dropout` and `accept` take `member_id` when an organiser acts for someone.
- `signup` takes `guest_name`. An organiser may add `"over_limit": true`.
- `dropout` with `"guest_only": true` (and optionally `guest_name`) keeps the member.
- `POST /trips` and `PATCH` take `description`, `meeting_point` and `contacts`
  (organisers' member ids).
- `cancel` takes an optional `reason`.
- `GET /trips` leaves out started trips unless `?past=true`.
- A trip also has `starts_at_local`, `going_count`, and the caller's own
  `status`, `position` and `guest_names`.

## Looking after the data

Everything is in `DATA_DIR`. Back it up with the server stopped, or with
`sqlite3 club.db ".backup copy.db"`. After restoring an older copy, later changes
are lost and some emails may be sent again. The outbox is never cleared by the
service and holds addresses and login links, so keep `DATA_DIR` private and
clear out old files. Erasing a member does not touch files already there.

## Code and tests

`club/api.py` lists the routes; the rules are in `club/bookings.py`.

    python3 -m unittest discover tests

The tests start real servers on 127.0.0.1.
