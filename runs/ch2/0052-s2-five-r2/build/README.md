# Club trips

Back end for a walking club: trips with limited places, waiting lists, email login links and
reminders. Python 3.9+, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest -v        # starts real servers on local ports

`ORGANISER_EMAIL` is used when there is no organiser yet (the first start). That person can then log
in and add everyone else.

**There is no real mail yet.** Each email is written to `DATA_DIR/outbox/` as a JSON file, login
links included. Before members can use this, something has to send those files, and keep the
folder private. The server listens on 127.0.0.1 only, so it also needs an HTTPS proxy in front.

Back up `DATA_DIR/club.db` (with the server stopped): it holds everything.

## Settings

`config.json` (a `config.json` in `DATA_DIR` overrides it). Restart after a change.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Times in emails, and the reminder hour |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder at 09:00 club time, two days before |
| `late_window_hours` | 24 | Within this, freed places are offered, not given out |
| `empty_place_alert_hours` | 6 | When trip contacts hear about empty places |

## Where to look

| File in `club/` | What is in it |
|---|---|
| `routes.py` | Every endpoint and who may call it |
| `bookings.py` | The sign-up, guest and waiting-list rules |
| `trips.py`, `members.py` | Managing trips; members and login |
| `timed.py` | Reminders and alerts |
| `messages.py` | The wording of every email |
| `web.py`, `db.py`, `mail.py` | HTTP, the database, the outbox |

## Calls for the screens

Those in `CONTRACT.md`, plus:

- `POST /trips/{id}/accept`: take a place offered in the late window.
- `signup` takes `guest_name`; sending it again adds or renames the guest, and `null` removes them.
- `signup`, `dropout` and `accept` take `member_id`, so organisers can act for someone.
- `GET /members` (organisers), `GET /me`, `PATCH /members/{id}`.
- Trips take an optional `description` (meeting point, what to bring) and, on create or change,
  `contacts` (organisers' member ids).
- Trips are returned with `cancelled`, `your_status`, and where relevant `your_position` and
  `your_guest`. A single trip also has `contact_names`.
- `GET /trips?include_past=true` includes trips that have started.

A refused call returns `{"error": "..."}`, worded so it can be shown to the person.

## Choices made where the client hadn't decided

Please check these with the club.

**Places**
- Organisers take a place like anyone else. No limit on trips per member. Sign-ups open at once.
- Organisers can't force someone onto a full trip; they can raise the number of places, and the
  waiting list goes first.
- A member with a guest, with only one place free: both wait. Removing the guest is allowed.
- Late window: a free place is reserved for those who were waiting when it came free, until the
  trip starts. If none of them remain on the list, it is offered to whoever has joined since.
- Once a trip starts, the waiting list is kept as a record and nothing more happens to it.

**Trips**
- Moving a trip keeps everyone's place, emails them, and sends a new reminder in due course.
  Changing the title or description, or reducing places, emails nobody.
- A cancelled trip can't be reinstated; make a new one. New trips aren't announced by email.
- The empty-place alert is sent once per trip (again only if the trip is moved), including for a
  trip that never filled.

**Emails and privacy**
- Members get a confirmation when they sign up, join a waiting list or drop out.
- Members see contacts and other people as "Mary O.", and guests as "guest of Mary O.".
- Phone numbers are not hidden from organisers after a trip.

**Members**
- Organisers can edit anyone; members can change their own name and phone.
- Adding a removed member's address again restores their record and history.
- The last organiser can't be removed or demoted.

## Not built

Bulk import from a spreadsheet (add members one at a time, or script `POST /members`), attendance
and no-shows, and any limit on how often a login link can be requested. Add that limit before
putting this on the public internet.
