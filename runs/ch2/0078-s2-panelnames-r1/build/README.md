# Walking club trip sign-ups

The back end for trip sign-ups: members, trips, waiting lists and email. Python 3.9 or later,
standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. To serve members over the internet, put it behind a web server
that provides HTTPS.

The emailed sign-in link points at `https://club.example/login?token=...`. That address is a
placeholder (`LINK` in `club/auth.py`): change it when the screens have a real one.

## Looking after it

**Settings** are in `DATA_DIR/config.json`, created on first start. Edits apply without a restart.
If you make a mistake the previous values stay in use and `errors.log` says why. A mistake present
at startup stops the service from starting.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | This close to a trip, a free place goes to whoever accepts first |
| `claim_hours` | 24 | How long someone has to take a single place offered without their guest |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out, in club time |
| `timezone` | `Europe/London` | The club's time zone, used in emails |
| `club_contact` | `""` | Where replies go if an email has no trip contacts |

**Email wording** is in `templates/`, one file per kind: a `Subject:` line, a blank line, then the
message. Words in `{braces}` are filled in. You can remove them or move them, but each email only
understands those its original uses (the originals are in `club/original_templates/`). If a file
has a mistake, the original is sent and `errors.log` says why. In `late_dropout`, which goes to
organisers, `{member_name}` is the person who gave up the place.

**Sending real email.** By default each email is written to `DATA_DIR/outbox/`. To use a mail
service, set `MAIL_SENDER` to the name of a Python module with a `send(message)` function.
`message` is a dictionary with `to`, `subject`, `body`, `kind`, `reply_to` (a list) and `id`
(the same on every attempt). Raise an exception if it can't be sent, and use a time limit on
network calls, because emails are sent one at a time. Failed mail is retried for 24 hours and
listed at `GET /mail/failures`.

**Loading existing members** from a CSV file with the header `name,email,phone`:

    DATA_DIR=./data python3 import_members.py members.csv

**Problems** are written to `DATA_DIR/errors.log`. Nobody is told if the service stops.

**Backups:** copy `DATA_DIR` daily (best while the service is stopped, or copy `club.db` with
`sqlite3 club.db ".backup copy.db"`). Restoring loses later changes and may send some emails again.
Erasing a member does not remove them from old backups or from emails already in the outbox.

## Calls

JSON in and out. Every call except the first three needs `Authorization: Bearer <session>`.
A refusal is `{"message": "..."}`, written to be shown to the member as it is.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | Same reply for everyone; 3 links an hour |
| `POST /login` `{token}` | anyone | Link lasts 7 days, session 90 |
| `POST /logout`, `POST /logout/all` | member | This device, or every device |
| `GET /trips`, `GET /trips?past=true` | member | Upcoming, or all |
| `GET /trips/{id}` | member | With the people lists the viewer may see |
| `POST /trips/{id}/signup` `{guest_name?}` | member | Also adds a guest to a booking |
| `POST /trips/{id}/dropout` | member | |
| `DELETE /trips/{id}/guest` | member | |
| `POST /trips/{id}/accept` | member | Takes an offered or late free place |
| `POST /trips` `{title, starts_at, places, description?}` | organiser | |
| `PATCH /trips/{id}` | organiser | Those fields, or `contacts` (organiser IDs) |
| `POST /trips/{id}/cancel` `{reason?}` | organiser | |
| `GET /members`, `POST /members` | organiser | |
| `PATCH /members/{id}`, `DELETE /members/{id}` | organiser | |
| `POST /members/{id}/erase` | organiser | Removes their personal details for good |
| `GET /log`, `GET /mail/failures` | organiser | |

Organisers act for a member on `signup`, `dropout`, `guest` and `accept` by adding `member_id`.

Times are UTC (`2027-05-01T08:00:00Z`). Every trip has `me`: your `status` (`going`, `waiting`,
`offered` or `none`), `position`, `guest_name`, `offer_expires_at` and `can_accept`.

## Choices the committee might want to revisit

These were not settled in advance, so the code takes a view:

- If every member with a guest lets a single-place offer lapse, the place stays open. The next
  person signing up alone gets it.
- A member signing up alone while an offer is held waits. If the offer lapses, they get the place,
  ahead of further offers.
- Adding a guest is refused unless there is room now. A waiting member needs two free places.
- Signing up again with a different guest name changes nothing. Remove the guest, then add one.
- Organisers can't go over a trip's limit for one person; raise the number of places instead.
- The list of others going, as members see it, leaves out the member looking.
- A late drop-out notice goes to `club_contact` if the trip has no contacts.
- The first organiser is named "Organiser" until changed with `PATCH /members/{id}`.

## The code

| File | What is in it |
|---|---|
| `club/bookings.py` | Every rule about who gets a place, and reminders |
| `club/trips.py`, `club/members.py`, `club/auth.py` | Trips, the membership list, signing in |
| `club/web.py` | The calls and who may make them |
| `club/mail.py` | Templates, queueing, sending and retrying |
| `club/app.py` | Start-up and the timer |

Run the tests with `python3 -m unittest discover -s tests`. They start real servers on local ports.
