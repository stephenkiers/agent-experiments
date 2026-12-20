# Walking club trips

Back end for trip sign-ups: JSON over HTTP, Python 3.9+ standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

The endpoints in `CONTRACT.md` are all there. `ORGANISER_EMAIL` is only needed on the
first start; that person is named "Organiser" until changed with `PATCH /members/{id}`.

## Endpoints beyond the contract

| Call | Who | Notes |
|---|---|---|
| `POST /logout`, `POST /logout/all` | logged in | this device / every device |
| `GET /members` | organiser | includes removed members |
| `PATCH /members/{id}` | organiser | `name`, `email`, `phone`, `organiser`; 404 for a removed member. A new address ends the member's logins and old links |
| `POST /trips/{id}/accept` | waiting member | takes a free place in the late window |
| `DELETE /trips/{id}/guest` | member | |
| `POST /trips/{id}/reopen` | organiser | puts a cancelled trip back on with its bookings and emails them; 409 once its start time has passed |
| `POST /trips/{id}/copy` | organiser | `starts_at`; new trip with the same title, places, meeting point, waiting-list limit and contacts (current organisers only), nobody booked |
| `GET /me/trips` | logged in | the caller's bookings on trips not yet started or cancelled, soonest first: `id`, `title`, `starts_at`, `meeting_point`, `status` (going, waiting, offered), and `position` unless going |
| `GET /trips?past=true` | logged in | includes started trips |
| `GET /stats` | organiser | `members` (not removed ones); for trips not started or cancelled: `upcoming_trips`, `places`, `places_taken` (guests included), `waiting` (bookings; a member with a guest is one) |
| `GET /log`, `GET /mail/failures` | organiser | history; mail that failed |

`signup` takes `guest_name`. Organisers can pass `member_id` to `signup`, `dropout`,
`accept` and `guest` to act for someone who phones. `PATCH /trips/{id}` takes `contacts`
(a list of organiser ids). `POST /trips` and `PATCH /trips/{id}` take `meeting_point` (one line,
up to 200 characters; empty clears it; changing it sends no email). Trips also carry `meeting_point`, `cancelled`, `contacts`, `me`
(`status`: going, waiting, offered or none; `position` when waiting) and `my_guest_name`.
`POST /trips` and `PATCH /trips/{id}` take `reserve_limit`, the most bookings that may wait (a
member with a guest is one): a whole number, 0 or more, or `null` for no limit (the default).
A sign-up that would have to wait on a full list gets 409 `waiting_list_full`.
Refusals are `{"error": code, "message": sentence}`.

## Booking rules

See the top of `club/bookings.py`.

## Settings: `DATA_DIR/config.json`

Created on first start; restart after editing. A mistake stops the server with a message.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | when free places stop being handed out automatically |
| `signup_closes_hours` | 0 | sign-ups (new bookings and added guests, organisers' included) are refused less than this many hours before the start; 0 means open until the start |
| `reminder_days`, `reminder_hour` | 2, 9 | reminder time, in club time |
| `timezone` | Europe/London | times in emails |
| `guest_limit` | 1 | guests per member per trip (0 or 1) |
| `login_link_days`, `session_days` | 7, 90 | |
| `login_links_per_hour` | 3 | per address |
| `mail_retry_minutes`, `mail_retry_hours` | 5, 24 | |
| `club_contact` | empty | replies when a trip has no contacts; empty means the first organiser |

## Email

* Wording is in `templates/<kind>.txt`: a `Subject:` line, a blank line, the body.
  Changes apply to the next email. If an edit breaks a file, the original wording is
  sent and the problem noted in `DATA_DIR/server.log`. Placeholders allowed in each
  are listed in `club/wording.py`.
* By default mail is written to `DATA_DIR/outbox/`. To use a mail service, set
  `MAIL_SENDER` to an importable module with `send(message)`; `message` has `to`,
  `subject`, `body`, `kind` and, for trip mail, `reply_to` (a list). Raise an exception
  on failure, and set a network timeout: a call that never returns holds up all mail.

## Running it

* Errors go to `DATA_DIR/server.log`. Nothing alerts anyone if the server stops.
* There are no backups: copy `DATA_DIR` regularly. Restoring an old copy loses later
  sign-ups and may send some emails again.
* The server speaks plain HTTP on 127.0.0.1. Put it behind an HTTPS proxy, which
  should also limit request rates.
