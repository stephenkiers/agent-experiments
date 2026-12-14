# Club trips

The back end for a walking club's trip sign-ups: members log in by emailed link, sign up,
drop out, join waiting lists, and get email when something changes for them.

## Run

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Python 3.11 or later, standard library only. It listens on 127.0.0.1. Email is written to
`DATA_DIR/outbox/`, one JSON file each; something else has to send those.

## Check before shipping

    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements-dev.txt
    python3 check.py

This runs lint (ruff), a strict type check (mypy) and the tests.

## Settings

Optional, in `DATA_DIR/config.json`, read at start-up:

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone, used in emails and reminders |
| `late_window_hours` | 24 | Nobody is moved up automatically this close to the start |
| `reminder_days` | 2 | Reminder is sent this many days before |
| `reminder_hour` | 9 | ...at this hour, club time |
| `empty_place_alert_hours` | 6 | Tell the trip's contacts about empty places |
| `club_contact` | `ORGANISER_EMAIL` | Used when a trip has no contacts |

## Calls, beyond those in CONTRACT.md

- `POST /trips/{id}/accept`: a waiting member takes a free place.
- `signup` takes `guest_name` (`null` removes the guest). Organisers add `member_id` to
  `signup` or `dropout` to act for someone.
- `PATCH /trips/{id}` takes `contacts`, a list of organisers' member ids.
- `GET /trips?include_past=true` adds past trips (the latest 500).
- `POST /trips` accepts an `Idempotency-Key` header, so a retry does not make a second trip.
- Organisers also see `contacts` on a trip, and `guest_name` on a booking with a guest.
- Errors are `{"error": "...", "request_id": "..."}`; the id is in the server log.

## Decisions to confirm with the club

The client left these open; change any that are wrong.

- A new start time sends reminders again. A new title or start is emailed to everyone
  signed up or waiting; a change of places is not.
- Members get an email confirming their own sign-up, waiting-list place or drop-out, and
  one when they are removed from the club.
- Organisers can sign up like anyone else. An organiser signing someone up to a full trip
  puts them on the waiting list.
- In the last 24 hours, someone not yet on the list can take a free place directly.
  Offer emails go only to those whose whole booking fits.
- A guest can be renamed or removed. A waiting member adding a guest needs room for both.
- Organisers are not told about drop-outs, only about empty places. The alert also goes
  if a place first empties after the alert time, including on a trip set up that late.
- No limit on overlapping trips or trips per member.
- Adding a removed member's email again switches the same record back on.
- Members see other people's guests, and their own, as first name and initial. No phone
  number is held for a guest.
- There is no bulk import (add members with `POST /members`) and no extra trip details.

## Limits

1000 current members, 500 upcoming trips, 16 KB request bodies, 32 requests at once,
20 login emails per member per hour, 10 sessions per member.

## Known gaps

- The first organiser is created as "Organiser" with no phone number, and there is no call
  to edit a member. To fix it, add a second organiser, remove the first, and add them again.
- Nothing serves HTTPS; put it behind a proxy that does.

## Layout

`club/rules.py` holds the booking and timing rules; `bookings.py`, `trips.py`,
`accounts.py` and `timed.py` apply them; `store.py` is the database; `api.py` and `web.py`
are the HTTP side; `messages.py` is the wording of every email.
