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
     "club_contact": "secretary@example.org",
     "signup_closes_hours": 0}

`signup_closes_hours` (0 or more, default 0): when above 0, a new sign-up, or
adding a guest, less than that many hours before the start is refused with 409.
Dropping out and accepting an offered place still work, and so does repeating a
sign-up that changes nothing. It applies to organisers signing up for members too.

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
| `POST /trips`, `PATCH /trips/{id}` | also `meeting_point` (one line, up to 200 characters; empty clears it; returned on every trip as `""` when unset) and, on PATCH, `contacts`: organiser member ids |
| `reserve_limit` on trips | Whole number 0 or more, or `null` (default) for no limit, set with `POST /trips` or `PATCH /trips/{id}` and returned on every trip. When that many bookings already wait, a sign-up that would have to wait is refused with 409; 0 means no waiting list. Lowering it removes nobody. Copies and exports carry it |
| `POST /trips/{id}/reopen` | Organisers only. Puts a cancelled trip back on: bookings, going and waiting, are as they were, and each person is sent a `reopened` mail. A trip that is not cancelled is left alone (200); one whose start has passed is refused with 409. Members removed from the club meanwhile lose their places |
| `GET /me/trips` | Trips the caller is booked on (going, waiting or offered) that have not started or been cancelled, soonest first: `id`, `title`, `starts_at`, `meeting_point`, `status`, and `position` unless going |
| `GET /trips?include_past=true` | include trips that have started |
| `GET /export` | everything, for `IMPORT_FILE` (logins excluded) |
| `GET /stats` | organisers: `members` (not removed), and over trips not started and not cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings) |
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
