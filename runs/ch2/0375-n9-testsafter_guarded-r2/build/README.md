# Walking club trips

The back end for trip sign-ups. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

`ORGANISER_EMAIL` is only used on the very first start. The server listens on 127.0.0.1.

## Where things are

| Path | What it does |
|---|---|
| `club/booking.py` | Places, waiting list, late offers, reminders |
| `club/trips.py`, `club/members.py`, `club/auth.py` | Trips, members, logging in |
| `club/api.py` | The HTTP routes |
| `club/mail.py`, `club/notify.py` | Sending, retrying, who gets which email |
| `templates/` | Email wording (safe for the secretary to edit) |
| `club/wording.py` | Standard wording, used if a template is broken |

## Looking after it

- Settings are in `DATA_DIR/config.json`, written on first start. Restart after changing them.
- `signup_closes_hours` (default 0: open until the start) stops new sign-ups and new guests that
  many hours before a trip, organisers' sign-ups included. Dropping out, accepting an offered
  place and moving up from the waiting list carry on.
- **Nothing alerts you if the server stops.** Check that `GET /health` answers, and read
  `DATA_DIR/error.log`. Organisers should check `GET /mail/failures` now and then.
- **There are no backups.** Copy `DATA_DIR` regularly. After restoring an old copy, recent
  sign-ups are lost and some emails may be sent again.

## Email templates

The first line is `Subject: ...`, then a blank line, then the message. Available words:
`$name $trip_title $starts_at $old_starts_at $meeting_point $link $position $reason
$member_name $news`. Write `$$` for a dollar sign. A broken file is logged and the standard
wording is sent.

## Using a real mail service

Set `MAIL_SENDER` to an importable Python module with `send(message)`. `message` is a dict with
`to`, `subject`, `body`, `kind` and `reply_to` (a list). Raise an exception if sending fails; it
is then retried. Set a network timeout: a call that never returns holds up all later mail.

## Beyond CONTRACT.md

- `POST /logout`, `POST /logout/all`, `GET /me`
- `GET /me/trips`: the caller's upcoming, uncancelled bookings, soonest first
- `GET /stats` (organisers): `members` (current ones, organisers included), and for trips not
  yet started or cancelled, `upcoming_trips`, `places`, `places_taken` (guests included) and
  `waiting` (bookings, so a member with a guest counts once)
- `GET /members`, `PATCH /members/{id}` (`name`, `phone`, `email`, `organiser`, `hidden`),
  `POST /members/{id}/erase`
- `POST /trips/{id}/reopen` (organisers) puts a cancelled trip back on with its bookings, and
  emails everyone on it (`reopened`). Refused once the start time has passed. Members removed
  from the club in the meantime are not booked again.
- `POST /trips/{id}/copy` (organisers) with `{"starts_at": ...}` makes a new trip with the same
  title, places, meeting point, description and contacts, and nobody booked on it.
- `POST /trips/{id}/accept`, `GET /trips?past=true`, `GET /log`, `GET /mail/failures`
- Trips also take `meeting_point` (one line, up to 200 characters; `""` clears it), `description`
  and, on change, `contacts`.
- Trips take `reserve_limit`: the most bookings the waiting list may hold (a member with a guest
  is one booking). `0` means no waiting list, `null` (the default) means no limit. Lowering it
  removes nobody. A sign-up that would exceed it is refused with `waiting_list_full`.
- `signup`, `dropout` and `accept` take `member_id` from organisers. `signup` takes
  `guest_name`, `dropout` takes `guest_only`, `cancel` takes `reason`.
- Refusals are `{"error": code, "message": text}`.
