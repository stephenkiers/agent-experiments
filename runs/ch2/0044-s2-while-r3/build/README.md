# Walking club trips

The back end for signing up to trips. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only; put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used on the first start, to create the first organiser.
Emails are not sent: each is written to `DATA_DIR/outbox/` as JSON.

    python3 -m unittest discover tests

## Settings

`DATA_DIR/config.json`, re-read while running. Leave out any setting to keep its default.

    {"late_window_hours": 24, "reminder_days": 2, "reminder_hour": 9,
     "timezone": "Europe/London"}

A bad value is ignored, with a warning in the log.

## Where things are

| File | What is in it |
|---|---|
| `club/trips.py` | trips, places, guests, the waiting list: **the club's rules** |
| `club/reminders.py` | when reminders go out |
| `club/members.py` | members, login links, sessions |
| `club/http.py` | the list of calls and who may make them |
| `club/app.py` | transactions and the timer |
| `club/mail.py`, `db.py`, `settings.py` | outbox, tables, clock and config |

Data is in `DATA_DIR/club.db` (SQLite). Back up that file.

## Club rules

- A member may bring one named guest, who takes a place. The two are one booking.
- Full trip: join the waiting list. A free place goes to the first booking waiting
  that fits, so a single can pass a pair, who stay first in line.
- In the last `late_window_hours` nobody is moved up. Everyone waiting is emailed
  and the first to accept gets the place. Someone signing up then joins the list too,
  if others waiting could take the free place.
- Sign-ups and drop-outs close when the trip starts.
- Cutting places removes nobody. New sign-ups wait until there is room.
- Organisers can act for a member, under the same limits as the member.
- Removing a member switches them off; past trips still show them. Adding the same
  email again switches them back on. The only organiser can't be removed.
- A started or cancelled trip can't be changed.

## Notes for whoever builds the screens

Calls take and return JSON. All but the first three need `Authorization: Bearer <session>`.
A refused call returns `{"error": "..."}`, written to be shown to the user.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | `name`, `phone` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` (`?past=true` for past ones too) | member | |
| `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | any of those three |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | optional `guest_name`, `member_id` |
| `POST /trips/{id}/dropout` | member | optional `member_id` |
| `POST /trips/{id}/accept` | member | optional `member_id` |

- `member_id` is for organisers acting for someone else.
- To add or rename a guest, sign up again with `guest_name`. To remove one, send
  `"guest_name": null`. Leaving it out changes nothing.
- Every trip has `cancelled` and `my_booking` (`null`, or `status`, `position`, `guest_name`).
- On `GET /trips/{id}`, organisers see `going` and `waiting` with names, phones and guests.
  A member with a place sees `going`: the others, as "Mary O.". Other members see only counts.
- A login link works for 7 days, more than once. A session lasts 90 days.

The first organiser is named "Organiser"; set a real name with `PATCH /members/{id}`.
