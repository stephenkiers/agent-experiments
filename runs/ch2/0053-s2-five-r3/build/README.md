# Walking club trips

Back end for signing up to trips with limited places. JSON over HTTP, Python 3
standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only and serves plain HTTP, so put an HTTPS proxy in
front of it before real members use it. Outgoing mail is written to
`DATA_DIR/outbox/`, one JSON file each; something else has to send it.

Back up `DATA_DIR/club.db`; it holds everything except the outbox. If
`DATA_DIR/now.txt` exists it replaces the clock, so never leave one on a live
server.

## Settings

Optional, in `DATA_DIR/config.json`, read at start-up:

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder |
| `late_window_hours` | 24 | Within this time of the start, freed places are claimed, not given out |
| `reminder_days` | 2 | Days before the trip to send the reminder (at least 1) |
| `reminder_hour` | 9 | Hour of that day, club time |
| `empty_place_alert_hours` | 6 | When the trip's contacts are told about empty places |

## How it behaves

### Places

- First come, first served. Leaders who go take a place like anyone else.
- A booking with a guest takes two places. One guest per booking. A pair waits
  together; if one place frees up, the next single person gets it.
- A freed place goes to the waiting list at once. In the late window, everyone
  waiting is emailed and the first to accept gets it. Someone who joins the list
  afterwards can't take that place from them, unless none of them is left who can.
- Lowering the places removes nobody. The trip is just over-full.
- Once a trip starts, or is cancelled, bookings are frozen. Cancelling can't be
  undone; create a new trip.
- An organiser can act for a member, but can't force them on to a full trip.
  Raise the places instead (the waiting list is served first).

### Email

- Members are emailed about every change to their booking, including their own.
- Moving a trip keeps everyone's place, emails them, and sends a new reminder
  when due. Changing only the title or contacts sends nothing.
- New trips are not announced by email.
- The empty-place alert goes once for each start time, to the trip's contacts
  (or all organisers if none is left). It includes trips that never filled.

### Members

- Removing a member switches them off. Past trips still show them. Adding the
  same address again creates a new member with no bookings.
- There must always be at least one organiser. `ORGANISER_EMAIL` is only used
  when the database is empty.
- Asking for a login link with an unknown address replies 200 and sends nothing.

## API

[CONTRACT.md](CONTRACT.md) lists the main calls. These are also available, or
add to it:

| Call | Who | Notes |
|---|---|---|
| `GET /members` | organiser | Current members, with ids |
| `PATCH /members/{id}` | organiser, or yourself | Organiser: `email`, `name`, `phone`, `organiser`. Yourself: `name`, `phone` |
| `GET /trips?past=1` | anyone logged in | Includes trips that have started |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Also take `contacts`: a list of organisers' ids |
| `POST /trips/{id}/signup` | member | `guest_name` adds or renames a guest; `null` removes them |
| `POST /trips/{id}/accept` | member | Claim a place freed in the late window |

For `signup`, `dropout` and `accept`, an organiser may send `member_id` to act
for someone else.

Trips also carry `cancelled` and, if you are on the trip, `your_booking`
(`status`, `position` when waiting, `guest_name`). A single trip lists
`contacts`. Members with a place see the others as `{"name": "Mary O."}`, with
`"guest": true` if they are bringing one. Guest names and phone numbers are
shown to organisers only.

## Not included

Bulk import of members, meeting points or descriptions on trips, attendance
records, and payments.

## Code

| File | Contents |
|---|---|
| `club/bookings.py` | Who gets a place. Start here |
| `club/trips.py`, `club/members.py` | Managing each, and what people may see |
| `club/scheduler.py` | Reminders and the empty-place alert |
| `club/emails.py` | All email wording |
| `club/api.py` | Routes and permissions |
| `club/db.py` | Schema, transactions, outbox |

## Tests

    python3 -m unittest discover -s tests

They start real servers on local ports.
