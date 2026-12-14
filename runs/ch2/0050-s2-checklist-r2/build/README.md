# Walking club trips

The back end for booking places on club trips. Python 3.9 or later, standard
library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests
```

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
**Emails are not sent**: each is written to `DATA_DIR/outbox/` as a JSON file
(`to`, `subject`, `body`, `kind`, and `reply_to` for trip emails) for something
else to deliver.

## Settings

Optional `DATA_DIR/config.json`, read at start:

```json
{"late_window_hours": 24, "reminder_days": 2, "reminder_hour": 9, "timezone": "Europe/London"}
```

## API

[CONTRACT.md](CONTRACT.md) describes the main calls. In addition:

| Call | Who | Notes |
|---|---|---|
| `GET /members` | organiser | Everyone, including those switched off |
| `PATCH /members/{id}` | organiser, or yourself | `name`, `phone`; organisers also `email`, `organiser` |
| `GET /trips?past=true` | logged in | Includes trips that have started |
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `POST /trips/{id}/signup` | member | Optional `guest_name`; send again to add or rename a guest |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` withdraws just the guest |

Organisers can add `member_id` to sign-up, accept and drop-out to act for
someone. `POST`/`PATCH /trips` take `contacts`, a list of organisers' ids.

Trips also carry `cancelled`, `contacts`, `starts_at_local` (club time) and
`my_booking` (your status, waiting position and guest, or `null`). `starts_at`
is returned in UTC. A time sent without an offset is read as club time.

## Rules decided while building

The client left these open. Worth confirming with the committee.

**Booking**
- Members can drop out until the trip starts. If someone with a place drops out
  in the late window, the trip's contacts are emailed.
- In the late window a free place is held for people already waiting. A newcomer
  joins the list and can accept it like anyone else on it.
- Organisers follow the same rules as everyone: no going over the limit or
  jumping the list. Raise `places` to fit someone in. An organiser who walks
  signs up and takes a place.
- A trip with more people than places refuses sign-ups altogether.
- A waiting member can add a guest only if there is room for both.
- No block on overlapping trips, no booking cap, no per-trip closing time.

**Emails**
- Members get an email for every change to their booking, including their own.
- A change of title or start time emails everyone going or waiting. A change in
  the number of places emails only those it affects.
- A new start time means a new reminder.
- Trip organisers are not told when a trip fills up.

**Trips and members**
- Trips must be created or moved to a future time. Once started, the time and
  places are fixed. A cancelled trip cannot be reinstated.
- Guests appear to others on the trip as first name and initial.
- Adding the email of a switched-off member brings them back with their history.
- There is always at least one organiser. `ORGANISER_EMAIL` is used only when
  there is none.
- History is kept indefinitely. There is no bulk import.

## Looking after it

| File | What is in it |
|---|---|
| `club/bookings.py` | Places, waiting list, late window, guests |
| `club/trips.py` | Creating and changing trips; who sees what |
| `club/members.py`, `club/auth.py` | Membership and logging in |
| `club/reminders.py` | When reminders go |
| `club/messages.py` | The wording of every email |
| `club/web.py` | Routes, permissions, server start |
| `club/store.py` | Database tables and transactions |

Everything is in `DATA_DIR/club.db` (SQLite). Back it up: it holds the members'
details. Requests are handled one at a time, which is ample for a club of a few
hundred and means two people cannot get the same last place.

## Before going live

- There is no limit on how often a login link can be requested, so add rate
  limiting in the web server.
- The database layout has no migrations; changing a table needs one written.
