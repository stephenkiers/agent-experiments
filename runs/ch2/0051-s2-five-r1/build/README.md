# Walking club trips: back end

Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1. Put a web server that handles HTTPS in front of it to publish it.
Everything is kept in `DATA_DIR`: `club.db` (back this up) and `outbox/`, where each email is
written as a JSON file. **Nothing is actually sent**: something else has to deliver the outbox.

Tests: `python3 -m unittest discover tests`

## Settings

`config.json` here, overridden by `DATA_DIR/config.json`. Restart after changing.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone, used in emails and for reminders |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder goes at 09:00, 2 days before the trip |
| `late_window_hours` | 24 | Within this, freed places are offered rather than given |
| `empty_place_alert_hours` | 6 | Trip contacts are told if places are still empty |

## Loading the existing members

    DATA_DIR=data python3 import_members.py members.csv     # columns: name,email,phone

## Calls, beyond those in CONTRACT.md

| Call | Who | Notes |
|---|---|---|
| `GET /me` | logged in | Your own details |
| `GET /members` | organiser | `{"members": [...]}` |
| `PATCH /members/{id}` | organiser, or yourself | Members may change only their own `name` and `phone`; organisers also `email` and `organiser` |
| `POST /trips/{id}/accept` | waiting member | Take an offered place |
| `GET /trips?past=true` | logged in | Includes trips that have started |

- Trips also have `description` (optional, free text) and `cancelled`; organisers see and set `contacts` (organiser ids).
- A trip also tells you `my_status`, and where relevant `my_guest_name`, `my_position` and `can_accept`.
- `signup`, `dropout` and `accept` take `member_id` when an organiser acts for someone.
- `signup` takes `guest_name`. Sent again it adds or renames the guest; `null` removes them.
- Refusals are `{"error": "a message fit to show the user"}`.

## Rules worth knowing

The waiting-list rules are described at the top of `club/bookings.py`. Where the club had no
view, these were chosen; change them if they turn out wrong.

**Places**
- Organisers take a place like anyone else, and cannot force someone onto a full trip.
  To make room, raise `places` (the waiting list moves up first).
- A guest is refused when only one place is left; the member can sign up alone.
- In the last 24 hours, a freed place is held for those who were waiting when it came free.
- When a trip starts, the waiting list is left as it was, for the record.
- No limit on how many trips a member can be on. Sign-ups open as soon as a trip exists.

**Emails**
- No confirmations of your own actions; you are emailed when someone or something else changes things.
- A new date or time emails everyone booked or waiting; they keep their place and get a new
  reminder. Title, description and places changes send nothing.
- No announcement of new trips.
- The empty-place alert is sent at most once per trip time, including for trips that never filled.
  A trip that is full at the 6-hour mark alerts later if a place then comes free.

**Trips and members**
- A cancelled trip cannot be reinstated; create a new one.
- Reminders name the trip contacts (first name and initial, no phone numbers).
- Adding a removed member's address again brings back their old record, without old future bookings.
- There is always at least one organiser.
- Not built: attendance records, and hiding phone numbers after a trip.
