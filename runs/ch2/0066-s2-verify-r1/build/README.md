# Walking club trips: back end

Members sign up for trips with limited places, drop out, or wait for a place.
Organisers set trips up and see who is coming. Python 3 standard library only
(3.9 or later, on a system with a time zone database).

## Running it

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

- It listens on `127.0.0.1` only. To put it on the internet, run it behind a web
  server that provides HTTPS and limits how often `/login/request` can be called.
- Emails are **not sent**. Each is written to `DATA_DIR/outbox/` as a JSON file;
  something else has to deliver them.
- Everything is kept under `DATA_DIR` (`club.db` and `outbox/`). Back that up.
- `DATA_DIR/now.txt`, if present, overrides the clock. It is for testing only.

To load the existing members from a CSV with columns `email,name,phone`:

    DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 import_members.py members.csv

## Settings

`config.json` here, overridden key by key by `DATA_DIR/config.json`. Restart
after changing them.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Time zone for emails and the reminder hour |
| `late_window_hours` | 24 | From this long before a trip, nobody is moved up automatically |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder goes this many days before, at this hour |
| `empty_place_alert_hours` | 6 | Tell trip contacts about empty places from this long before |
| `club_contact` | organiser's address | Gets that alert if a trip has no contacts |

## API

`CONTRACT.md` has the main calls. Also:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `signup` with `guest_name` | member | One guest. Call again to add or rename; `null` removes |
| `signup`, `accept`, `dropout` with `member_id` | organiser | Act for a member |
| `PATCH /trips/{id}` with `contacts` | organiser | List of organiser ids |
| `GET /members`, `PATCH /members/{id}` | organiser | List members; change `name`, `phone` |
| `GET /trips?include_past=true` | member | Past trips are otherwise left out |

Trips also carry `cancelled`, and `my_booking` if you are on them. In `going`
and `waiting`, a guest appears as `guest_name` on the member's entry. The first
organiser starts with the name "Organiser"; change it with `PATCH /members/{id}`.

## Decisions to check with the club

The client left these open or said "your call".

**Places and guests**
- In the late window, someone new does not jump ahead of waiting people who could
  use a free place. They join the list, are emailed the offer and can accept.
  The same applies to a member adding a guest.
- When one place is free in the late window, members waiting with a guest are
  emailed too, and told they can only accept once two places are free.
- A waiting member cannot add a guest while the trip is full.
- An organiser signing someone up for a full trip puts them on the waiting list.
  To squeeze them in, raise `places`.
- An over-full trip still accepts names on its waiting list.
- No limit on overlapping trips or on how many trips a member can be on.
- Organisers can sign up like anyone else.

**Email**
- Members get a confirmation for their own actions.
- A new start time emails everyone on the trip and reminds those going again.
  Title and place-count changes send nothing by themselves.
- Organisers are not emailed about late drop-outs. The empty-place alert goes
  once per trip, including when a place empties after the alert time.
- A removed member is told which upcoming trips they have been taken off.

**Other**
- A removed member added again with the same email gets their old record back.
- You cannot remove yourself, so there is always an organiser.
- Guests have no phone number; reach them through their member. Members see
  guests as first name and initial.
- Trips have no description, meeting point, cost or difficulty yet.
- Trips cannot be created in the past, or rescheduled once started.

## Code and tests

| File in `club/` | What is in it |
|---|---|
| `bookings.py` | Places, guests, waiting list: the rules are at the top |
| `trips.py`, `members.py` | Trips and what each person sees; accounts and login |
| `timers.py` | Reminders and empty-place alerts |
| `notices.py`, `mail.py` | Wording of emails; writing them out |
| `api.py`, `db.py`, `clock.py`, `config.py` | HTTP, storage, time, settings |

    python3 -m unittest discover tests

The tests start a real server on a free local port.
