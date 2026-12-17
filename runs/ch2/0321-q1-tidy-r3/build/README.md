# Walking club trip sign-up

The back end for signing up to club trips: members, trips, waiting lists and email.
Python 3.9 or later, standard library only.

    ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

## Environment

| Name | Meaning | Default |
|---|---|---|
| `PORT` | Port on 127.0.0.1 | 8000 |
| `DATA_DIR` | Where everything is kept | `data` |
| `ORGANISER_EMAIL` | The first organiser (needed on first start) | |
| `MAIL_SENDER` | Importable module with `send(message)` | writes to `DATA_DIR/outbox/` |
| `AUTH` | `link`, or `header` to trust `X-Member-Email` | `link` |
| `IMPORT_FILE` | An export to load on the first start | |

**`AUTH=header` trusts whoever sends the header.** Use it only behind a login
service that sets `X-Member-Email` itself and removes any copy sent by the caller.

## Settings

`DATA_DIR/config.json`, read at start; every key is optional. A mistake in it
stops the server rather than being ignored.

    {"club_name": "Walking Club", "timezone": "Europe/London",
     "reminder_days": 2, "reminder_hour": 9, "late_window_hours": 24,
     "guest_limit": 1, "empty_place_alert_hours": 6, "claim_hours": 24,
     "club_contact": "secretary@example.org", "signup_closes_hours": 0}

`signup_closes_hours` (0 or more, default 0): when above 0, new sign-ups (and
added guests) less than that many hours before the start are refused with 409.
Repeat sign-ups, drop-outs and accepting an offer still work. 0 means open until
the start.

The wording of each email is in `templates/`: a `Subject:` line, a blank line,
then the text. `$name`-style placeholders are filled in. Restart after editing.

## How places work

- A booking is a member and perhaps a guest; each person takes a place.
- A freed place goes to the first waiting booking that fits, so a single
  person can pass a member with a guest.
- If one place is free and only people with guests are waiting, it is held for
  each in turn (`claim_hours`); they may take it without the guest.
- Within `late_window_hours` of the start, everyone waiting is told and the
  first to accept gets it.
- Cutting a trip's places removes nobody. Once a trip starts, its list is fixed.
- If nobody is left as a trip's contact, replies go to `club_contact`.

## Calls

`CONTRACT.md` lists the main ones. Also:

| Call | Notes |
|---|---|
| `POST /trips/{id}/accept` | Take an offered place |
| `signup` / `dropout` / `accept` body | `guest_name` (sign-up); `member_id` (organisers acting for someone) |
| `PATCH /trips/{id}` | also `contacts`: organiser member ids, and `meeting_point` (one line, up to 200 characters; `""` clears it; `POST /trips` takes it too) |
| `reserve_limit` | On `POST`/`PATCH /trips/{id}`, and shown on every trip: a whole number, 0 or more, or `null` for no limit (default). When the waiting list holds that many, a sign-up that would have to wait is refused with 409; 0 means no waiting list. Lowering it removes nobody. Copies and `GET /export` carry it |
| `POST /trips/{id}/copy` | Organisers: a new trip like this one (title, places, meeting point, contacts); body `{"starts_at"}`, must be in the future; nobody booked, never cancelled |
| `POST /trips/{id}/reopen` | Organisers: put a cancelled trip back on. Everyone booked keeps their place or waiting position and gets a `reopened` email; members removed meanwhile are dropped quietly. Not cancelled: nothing changes, 200. Already started: 409 |
| `GET /trips?include_past=true` | include trips that have started |
| `GET /me/trips` | Any member: their upcoming, uncancelled trips, soonest first, each with `status` (`going`, `waiting`, `offered`) and, if not going, `position` |
| `PATCH /members/{id}` | Organisers: change `name`, `phone`, `email` (checked as when adding; an address used by another member is 409; 404 if removed). A new address replaces the old for login, and unused links sent to the old one stop working; bookings and sessions are kept |
| `GET /stats` | Organisers only: `members` (not removed), and for trips not started and not cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings waiting) |
| `GET /export` | everything, for `IMPORT_FILE` (logins excluded) |
| `GET /log` | what organisers did, and when |
| `GET /mail/failures` | mail that could not be sent |

Failed mail is kept and listed but not retried. The export and the data folder
hold personal details, so keep them private. Back up the whole of `DATA_DIR`
with the server stopped.

## The code

| File | Holds |
|---|---|
| `club/bookings.py` | sign-up, drop-out, and `settle`: who moves up or is offered a place |
| `club/timed.py` | reminders, expiring offers, empty-place alerts |
| `club/trips.py`, `club/members.py`, `club/auth.py` | the rest of the rules |
| `club/web.py` | routes, HTTP and JSON |
| `club/mail.py`, `club/notify.py` | queueing, templates, sending |
| `club/store.py`, `club/transfer.py` | database, export and import |

The server is meant to run as a single process.
