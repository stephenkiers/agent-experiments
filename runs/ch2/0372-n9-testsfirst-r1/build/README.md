# Walking club trips

The back end for signing up to trips: JSON over HTTP, Python 3 standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only; put a web server with HTTPS in front of it for members.
`ORGANISER_EMAIL` is used on the very first start to create the first organiser.

Load existing members once (CSV header `name,email,phone`; no emails are sent):

    DATA_DIR=./data python3 import_members.py members.csv

Tests: `python3 -m unittest discover tests`

## Settings: `DATA_DIR/config.json`

Optional. Changes apply without a restart. A mistake stops the server starting; a mistake
made while it runs is logged and the previous settings stay in force.

| Name | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | This close to a trip, a free place goes to whoever accepts first |
| `claim_hours` | 24 | How long someone has to take an offered place |
| `signup_closes_hours` | 0 | Above 0, no sign-ups (organisers' included) or added guests less than this many hours before a trip; 0 leaves them open until the start |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, club time |
| `timezone` | `Europe/London` | The club's time zone |
| `club_contact` | `""` | Reply address when a trip has no contacts |

## Email

With `MAIL_SENDER` unset, each email is a JSON file in `DATA_DIR/outbox/`. To use a mail
service, set `MAIL_SENDER` to the name of a Python module with `send(message)`. The message
is a dict with `id`, `to`, `subject`, `body`, `kind` and `reply_to` (a list). Raise an
exception if it was not sent, and use a network timeout. It is retried for 24 hours and
listed at `GET /mail/failures`. After a crash a message can be handed over twice; `id`
tells you it is the same one.

### Changing the wording

Edit the files in `templates/`. The first line is `Subject: ...`, then a blank line, then
the message. Words in `{braces}` are filled in; a line whose word has nothing to show (no
guest, no reason) is left out. If a file is broken, the copy in `templates/originals/` is
sent and `errors.log` says why, so don't edit the originals.

| Email | Sent when | Can use, besides `{member_name}` |
|---|---|---|
| `login` | a sign-in link is asked for | `{link}` (required) |
| `welcome` | a member is added | |
| `signed_up`, `promoted` | a place is taken or given | trip, `{description}`, `{guest_name}` |
| `waitlisted` | joining the waiting list | trip, `{description}`, `{guest_name}`, `{position}` |
| `dropped_out` | dropping out | trip |
| `guest_changed` | a guest is added, renamed or removed | trip, `{guest_name}` |
| `offer` | one place is offered to a member with a guest | trip, `{guest_name}`, `{deadline}` |
| `place_free` | a place frees up close to the trip | trip, `{guest_name}` |
| `trip_changed` | the date or time changes | trip, `{description}` |
| `trip_cancelled` | a trip is cancelled | trip, `{reason}` |
| `reopened` | a cancelled trip is put back on | trip, `{description}` |
| `reminder` | before the trip | trip, `{description}`, `{guest_name}` |
| `late_dropout` | to organisers; `{member_name}` is who gave up the place | trip |

"trip" means `{trip_title}` and `{trip_time}`.

## The API

`CONTRACT.md` has the main calls. All but `/health` and the two login calls need
`Authorization: Bearer <session>`. A refusal is `{"message": "..."}`, fit to show a member.

Also available:

- `POST /logout`, `POST /logout/all`
- `GET /members`, `PATCH /members/{id}`, `POST /members/{id}/erase` (organisers)
- `PATCH /members/{id}` corrects a current member (404 once removed). After a change of email
  address, unused login links stop working and mail still waiting goes to the new address.
  Devices already signed in stay signed in.
- `POST /trips/{id}/accept`, `DELETE /trips/{id}/guest` (organisers may pass `member_id`)
- `GET /trips?past=true`
- `GET /me/trips`: `{"trips": [...]}`, the trips you have a booking on that have not started and are
  not cancelled, soonest first. Each has `id`, `title`, `starts_at`, `meeting_point` and `status`
  (`going`, `waiting` or `offered`), plus `position` in the waiting list unless `going`.
- `POST /trips/{id}/copy` (organisers), body `{"starts_at": "..."}`: replies 201 `{"id": ...}` for a
  new trip with the same title, places, description, meeting point and contacts. Nobody is booked
  on it and no email is sent. Past and cancelled trips can be copied.
- `POST /trips/{id}/reopen` (organisers): puts a cancelled trip back on, with everyone booked as
  before, and emails them. Members removed in the meantime stay off. Does nothing if the trip isn't
  cancelled; refused (409) once its start time has passed.
- `GET /export` (organisers): `{"trips": [...]}`, every trip with its settings. No member details or
  bookings, and nothing loads it back; to back up, copy `DATA_DIR`.
- `GET /log`, `GET /mail/failures` (organisers)
- `GET /stats` (organisers): `members` (current ones, organisers included), and for trips not yet
  started or cancelled: `upcoming_trips`, `places`, `places_taken` (guests included) and `waiting`
  (bookings, so a member with a guest counts once).

Trips also have `description`, `meeting_point` (one line, up to 200 characters), `cancelled`, `cancel_reason`, `contacts` and `me` (your own
booking: `status` is `going`, `waiting`, `offered` or `none`). `POST`/`PATCH` of a trip take
`description`, `meeting_point` and `contacts`; cancelling takes an optional `reason`.
`reserve_limit` (in `POST`/`PATCH` too) is the most bookings the waiting list takes: a whole number,
or `null` for no limit. A sign-up that would have to wait beyond it is refused; those already
waiting stay when it is lowered. It can't be changed once a trip has started.

## How places are given out

All of it is in `club/waitlist.py`, explained at the top. Two choices worth knowing:

- A guest can't be added when there's no free place, even by someone still waiting.
- If everyone offered a single place lets it lapse, it is open to the next solo sign-up.

## Looking after it

- Copy `DATA_DIR` daily; the service makes no backups. Restoring an old copy loses later
  changes and may send some emails again. Copy it with the server stopped, or use
  `sqlite3 club.db ".backup copy.db"`.
- Problems go to `DATA_DIR/errors.log`. Nobody is told if the service stops.
- `DATA_DIR` holds personal details and, in the outbox, working sign-in links. Keep it private.
- Erasing a member does not clean emails already written to the outbox, or old backups.

## Where things are

`server.py` starts it. In `club/`: `app.py` (routes, timed work), `http.py`, `auth.py`,
`members.py`, `trips.py`, `bookings.py`, `waitlist.py`, `reminders.py`, `mail.py`,
`templates.py`, `stats.py`, `config.py`, `clock.py`, `db.py`.
