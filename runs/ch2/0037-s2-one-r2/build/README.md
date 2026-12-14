# Walking club trips: back end

Members sign up for trips with limited places, drop out and queue on a waiting list.
Organisers set trips up and see who is coming. JSON over HTTP, Python 3.9+, standard
library only.

## Running it

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put it behind a web server that does HTTPS. Everything is
kept in `DATA_DIR` (`club.db` and `outbox/`). **Back up that folder.**

The service does not send email itself. Each message is written to `DATA_DIR/outbox/` as
a JSON file (`to`, `subject`, `body`, `kind`); whatever delivers mail should send each
file and then delete it. Login links point at `https://club.example/login`; change that
in `club/mail.py` when the screens have a real address.

To add the existing members from a spreadsheet saved as CSV (columns `email`, `name`,
`phone`), use the same `DATA_DIR` as the server:

    DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 import_members.py members.csv

## Settings (`config.json`, restart after changing)

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `late_window_hours` | 24 | Closer to the start than this, nobody is moved up automatically |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out |
| `empty_place_alert_hours` | 6 | When the trip's contacts hear about empty places |
| `club_contact` | first organiser | Used when a trip has no contacts. **Set this.** |

## Endpoints

`CONTRACT.md` lists the main ones. In addition:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` `{"guest_name": "..."}` | member | Books with one guest, or adds or renames a guest. `null` removes the guest; leaving the field out changes nothing |
| `POST /trips/{id}/accept` | member | Takes a free place from the waiting list |
| `signup`, `dropout`, `accept` with `"member_id"` | organiser | Acts for that member |
| `PATCH /trips/{id}` `{"contacts": [ids]}` | organiser | Who hears about empty places |
| `GET /members` | organiser | Current members, with their ids |
| `GET /trips?past=true` | member | Includes past trips |

Trips also carry `cancelled`, and `my_booking` if you are on them. `guest_name` appears on
entries in `going` and `waiting` when there is a guest.

## Rules

As the club asked:

- A member and guest are one booking: both get a place or both wait. A smaller booking
  behind them may take a single free place.
- Outside the late window, free places go to the waiting list in order. Inside it, those
  who could take the place are emailed and the first to accept gets it.
- Cutting places below the number going removes nobody.
- Removed members are switched off, not deleted, so past trips still show them.

Choices we made where the club left it open (easy to change):

- **Emails.** Members get a confirmation of their own sign-ups and drop-outs. A new start
  time emails everyone on the trip and reminders are sent again for it; changing the title
  or places does not, apart from anyone moved up.
- **Organiser adds to a full trip:** the member joins the waiting list. Raise `places`
  first to fit them in.
- **Signing up in the late window:** if a place is free and your booking fits, you get it,
  even if others have been offered it and not answered.
- **Empty-place email:** sent once, the first time a place is empty within the alert
  period, so it also covers a drop-out after that point. There is no separate
  drop-out email to organisers.
- Members may join overlapping trips, and as many as they like. Organisers can sign up too.
- Adding a removed member's email again restores their old record (the CSV import does not).
- Organisers see a guest's name, with no separate phone number. Members with a place see
  guests as first name and initial.
- Trips that have started cannot be joined, left, cancelled, moved or resized.
- The club always keeps at least one organiser.

Not built: trip descriptions, meeting points or cost, and editing a member's details
(including the first organiser's name, which starts as the first part of their email).

## Code and tests

    club/http.py       web server          club/bookings.py   places and waiting list
    club/api.py        endpoints           club/trips.py      trips and who sees what
    club/store.py      database, outbox    club/members.py    members and logging in
    club/scheduler.py  timed emails        club/mail.py       wording of emails

    python3 -m unittest discover tests
