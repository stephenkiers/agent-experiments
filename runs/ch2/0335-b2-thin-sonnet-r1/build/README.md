# Walking club trips

Back end for signing up to trips, with waiting lists and email notices.
Python 3.9 or later, standard library only.

    ORGANISER_EMAIL=you@example.org PORT=8000 DATA_DIR=data python3 server.py
    python3 -m unittest discover tests

It listens on 127.0.0.1 only; put a web server with HTTPS in front of it.
Emails are written as JSON files to `DATA_DIR/outbox/`; something else has to
send them. Back up `DATA_DIR` (stop the server first, or use `sqlite3 .backup`).

To add the existing members from a CSV with headings `name,email,phone`:

    DATA_DIR=data python3 import_members.py members.csv

## Settings (`config.json`, read at start-up)

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Times in emails, and when 09:00 is |
| `club_contact` | first organiser | Gets the empty-place email if a trip has no contacts |
| `late_window_hours` | 24 | Within this, free places are offered, not filled |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `empty_place_alert_hours` | 6 | When contacts hear about empty places |

## API

`CONTRACT.md` lists the main calls. Also available:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/accept` | waiting member | Take an offered place |
| `signup`, `dropout`, `accept` with `member_id` | organiser | Act for a member |
| `signup` with `guest_name` | member | One guest. Send again to add or rename; `""` or `null` removes |
| `PATCH /trips/{id}` with `contacts` | organiser | List of organiser ids |
| `GET /trips?past=true` | logged in | Includes past trips |
| `GET /members` | organiser | Current members |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `organiser` |

A trip also has `cancelled`, and `you` (your status, guest, queue position) if
you are booked on it. Organisers see `contacts`, and each person's `guest_name`.
Members with a place see `going` as `[{"name": "Mary O."}]`, guests included.
The first organiser is named after their email address until you `PATCH` it.

## How places work

- A member and guest are one booking: they get places together or not at all.
- Before the late window, free places go down the waiting list in order. A pair
  that does not fit is passed over, and stays first in line.
- In the late window, when a place comes free, everyone waiting who fits is
  emailed and the first to accept gets it.
- Nobody, newcomers included, takes a free place directly while someone waiting
  could use it. A newcomer joins the list and may accept straight away.

## Decisions the club had not made

Worth confirming; each is easy to change.

- Members get an email for their own sign-ups, changes and drop-outs.
- A new start time emails everyone on the trip, and the reminder is sent again
  for the new time. Changes to title or places send nothing by themselves.
- An organiser adding someone to a full trip puts them on the waiting list. To
  squeeze them in, raise the number of places.
- A waiting member can add a guest and keeps their turn.
- No separate email for a late drop-out; the empty-place email covers the gap,
  including one that opens after the alert time (still once per trip).
- Organisers can sign up like anyone else. No limit on trips per member, and
  overlapping trips are allowed.
- Adding a removed member's email again restores the same record.
- Guests have a name only, no phone number.
- Trips have no description, meeting point or cost.
- The last organiser cannot be removed or demoted.

## Code

`club/rules.py` holds the place, reminder and alert rules: `settle` is run after
every change and four times a second by the timer. `signups.py`, `trips.py`,
`members.py` and `auth.py` handle requests, `messages.py` holds the email
wording, `store.py` the database, `app.py` the routes.
