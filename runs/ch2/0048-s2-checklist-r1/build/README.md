# Walking club trips: back end

Sign-ups, waiting lists, email login and reminders. Python 3.9+, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest          # tests
```

The server listens on 127.0.0.1 only. Put it behind a web server that provides HTTPS.
Emails are written to `DATA_DIR/outbox/` as JSON (`to`, `subject`, `body`, `kind`, and
`reply_to` for trip emails); something else has to send them. Back up `DATA_DIR`.

## Settings: `DATA_DIR/config.json`

Read at start, so restart after changing it. Every key is optional.

| Key | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | Within this time of a trip, free places are offered, not assigned |
| `reminder_days` | 2 | Days before the trip the reminder goes out |
| `reminder_hour` | 9 | Hour of that day, club time |
| `timezone` | `Europe/London` | Used for every time in emails |

## API

`CONTRACT.md` lists the main calls. The screens can also use:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/accept` | member | Take an offered place |
| `POST /trips/{id}/signup` | member | `guest_name` brings a guest, or adds one later |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` removes just the guest |
| `signup`, `dropout`, `accept` with `member_id` | organiser | Act for a member |
| `GET /trips?past=true` | anyone logged in | Include trips that have started |
| `GET /me` | anyone logged in | Own details |
| `GET /members` | organiser | All current members |
| `PATCH /members/{id}` | self or organiser | Self: `name`, `phone`. Organiser: also `email`, `organiser` |
| `POST`/`PATCH /trips` | organiser | Also `meeting_point`, `description`, `contacts` (member ids) |

Trips also carry `starts_at_local`, `cancelled`, `contacts` and `your_booking`.

## Rules

**From the club**

- A free place goes to the waiting list automatically. In the late window, everyone waiting
  is emailed and the first to accept gets it.
- A member may bring one guest, who takes a place. A pair that doesn't fit waits and keeps
  its turn; someone needing one place can go ahead of them.
- Cutting places never removes anyone.
- Members with a place see others as "Mary O."; only organisers see phone numbers.
- Removed members are switched off, not deleted.
- Login links last 7 days and can be reused; sessions last 90 days.

**Decided while building, where the club had no view. Please check these.**

- Members can drop out until the trip starts. A drop-out in the late window emails the
  trip's contacts. Organisers get no other alerts.
- A place freed in the late window is held for those waiting until the trip starts. Someone
  joining after it was offered goes on the list and can't accept it until offers go round again.
- Organisers acting for a member follow the same limits and queue. To fit someone in, raise
  the places.
- Organisers who walk sign up like anyone else and take a place.
- Members get an email for their own sign-ups, drop-outs and guest changes.
- Changing a trip's title, time or meeting point emails everyone booked or waiting.
  Changing places or description does not. A new time also earns a new reminder.
- Cancelled trips can't be reinstated; create a new one.
- Adding a former member's email switches them back on with their history.
- Other members' guests are shown, as first name and initial.
- Overlapping trips are allowed; there is no cap on bookings and no paid-up check.
- Nothing is purged automatically. Agree how long to keep former members' details, as
  data protection law expects a limit.

## Not done

Bulk import of members, a limit on how often a login link can be requested, and actually
sending the email.

## Layout

`club/bookings.py` holds the place and waiting-list rules and `club/mail.py` all email
wording. The rest: `api.py` (routes), `trips.py`, `members.py`, `web.py` (HTTP and timer),
`store.py` (SQLite), `clock.py`, `config.py`, `fields.py`.
