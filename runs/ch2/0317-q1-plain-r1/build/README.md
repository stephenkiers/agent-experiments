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

`signup_closes_hours` (0 or more, default 0): when above 0, a new sign-up, or
a guest added, less than that many hours before the start is refused with 409.
Dropping out, accepting an offered place and repeat sign-ups still work.
Organisers signing someone up are bound by it too.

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
| `PATCH /members/{id}` | Organisers: change `name`, `phone`, `email`; 409 if another member has the address; login links sent to the old address stop working |
| `PATCH /trips/{id}` | also `contacts`: organiser member ids |
| `reserve_limit` on `POST`/`PATCH /trips` | Whole number 0 or more, or `null` (default) for no limit on the waiting list. A sign-up that would have to wait when that many are already waiting gets 409; 0 means no waiting list. Lowering it removes nobody. Copies and exports carry it |
| `POST /trips/{id}/copy` | Organisers: new trip from `{"starts_at"}`; same title, places, meeting point and contacts; nobody booked, not cancelled |
| `POST /trips/{id}/reopen` | Organisers: put a cancelled trip that has not started back on. Everyone booked is booked as before and gets a `reopened` mail; members removed meanwhile are dropped. 200 if not cancelled (nothing happens); 409 once started |
| `GET /trips?include_past=true` | include trips that have started |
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

## Stats

`GET /stats` (organisers only) answers `members` (active), and over trips that
have not started and are not cancelled: `upcoming_trips`, `places`,
`places_taken` (guests included) and `waiting` (bookings waiting).
