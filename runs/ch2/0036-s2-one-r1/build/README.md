# Walking club trip sign-ups

The back end for trip sign-ups: members log in by emailed link, sign up, drop
out and wait; organisers set trips up and see who is coming. Python 3, standard
library only (tested with 3.14; it needs at least 3.9 for `zoneinfo`).

    ORGANISER_EMAIL=you@example.org DATA_DIR=data PORT=8000 python3 server.py

It listens on 127.0.0.1 only. To put it on the internet, run it behind a web
server that provides HTTPS. There is no mail sender: each email is written to
`DATA_DIR/outbox/` as a JSON file (`to`, `kind`, `subject`, `body`), and something
else has to send it. Those files include login links, so keep `DATA_DIR` private.

Back up `DATA_DIR` (the database is `club.db`); stop the server first, or use
`sqlite3 club.db .backup copy.db`.

## Settings (`config.json`, read at start-up)

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone, used in emails and for the reminder |
| `late_window_hours` | 24 | Inside this, free places are offered to the waiting list, not given out |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `empty_place_alert_hours` | 6 | When the trip's contacts are told of empty places |
| `club_contact` | `ORGANISER_EMAIL` | Gets that alert if a trip has no contacts left |

## Adding the existing members

    ORGANISER_EMAIL=you@example.org DATA_DIR=data python3 import_members.py members.csv

The CSV has a header line `email,name,phone`.

The first organiser is created with the name "Organiser" and no phone number. Set
them with `PATCH /members/{id}`.

## For whoever builds the screens

The calls in `CONTRACT.md`, plus:

| Call | Notes |
|---|---|
| `GET /members` | Organisers. Current members, with ids |
| `PATCH /members/{id}` | Organisers. `name`, `phone`, `organiser` |
| `POST /trips/{id}/signup` | `guest_name` adds a guest. Send again to add or rename; `null` or `""` removes; leave it out to change nothing |
| `POST /trips/{id}/accept` | Take a free place from the waiting list |
| `member_id` on signup, dropout, accept | Organisers acting for someone |
| `PATCH /trips/{id}` with `contacts` | List of organisers' member ids (also accepted when creating) |
| `GET /trips?include_past=true` | Past trips are otherwise left out |

Every trip also has `cancelled` and `my_booking` (`null`, or `status`, `position`
if waiting, and `guest_name`). Organisers' `going` and `waiting` entries carry
`guest_name`; members with a place get `going` as names only ("Mary O.").
Errors are `{"error": "a message fit to show the person"}`.

## The rules

**Places.** A member may bring one named guest. The two are one booking: they
get places together or wait together. Dropping out and rejoining puts you at the
back of the queue. When places free up, the waiting list moves up in order,
passing over a pair if only one place is left. In the last 24 hours nobody is
moved: everyone waiting is emailed and the first to accept gets it. A new
sign-up cannot take a free place that someone waiting could use; they join the
list and can accept like the others. Sign-ups and drop-outs close when the trip
starts.

**Organisers** can sign others up or drop them out. This follows the same rules,
so on a full trip the person goes on the waiting list; raise the places if
needed. Cutting places below the number going removes nobody.

**Email.** Members are told of everything that happens to their booking,
including what they did themselves, and of changes to a trip's title or start
time and cancellations. Reminders go to those with a place, once; after a change
of start time, again if the new reminder time is still ahead. The empty-place
check is made once, at the set time (at once for a trip created later than
that). A drop-out after the check does not alert the contacts again.

**Members.** Removing someone switches them off: they are logged out, their
future places are passed on, and past trips still show them. They are not
emailed. Adding the same email again restores them. There must always be one
organiser.

**Not limited:** overlapping trips, number of trips per member, and organisers
going on trips. Trips have no description, meeting point or cost yet.

## Code and tests

`club/api.py` (routes), `bookings.py` (places and waiting list), `trips.py`,
`members.py`, `auth.py`, `timed.py` (reminders and alerts), `messages.py` (all
email wording), `store.py` (database).

    python3 -m unittest discover tests
