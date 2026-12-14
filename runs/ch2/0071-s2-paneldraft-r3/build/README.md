# Walking club trips (back end)

Members sign up for trips, drop out and queue on waiting lists; organisers set trips up and see
who's coming. JSON over HTTP, Python 3 standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` creates the first organiser on the very first start; changing it later does
nothing. The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.

Tests: `python3 -m unittest discover tests` (they start real servers on local ports).

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after changing it. A bad value stops the server with a message.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and `*_local` fields |
| `late_window_hours` | 24 | Within this, free places are offered, not handed out |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder: this many days before, at this hour |
| `guests_per_member` | 1 | Guests each member may bring on a trip |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long a login lasts |
| `login_links_per_hour` | 3 | Per email address |
| `club_contact` | first organiser | Where replies go if a trip has no contacts |

## The rules

- First come, first served. A freed place goes to the first person waiting who fits, at once.
- A member and guest go or wait together. A pair that doesn't fit is passed over but keeps its spot.
- In the last 24 hours, free places are emailed to everyone waiting who fits; first to accept gets
  it. Others can sign up directly only if nobody waiting could use the place.
- Nothing closes before the start. Once a trip starts it is frozen.
- Cutting places removes nobody; the trip is over-full until people drop out.
- Removed members are switched off, not deleted. Adding the same address brings the record back.
- There is always at least one organiser.

## Calls

All need `Authorization: Bearer <session>` except `/health`, `/login/request` and `/login`.
"Org" means organisers only.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | Same reply for members and strangers |
| `POST /login` `{token}` | anyone | Returns `session`, `member_id`, `organiser` |
| `POST /logout`, `POST /logout/all` | member | "all" also cancels unused login links |
| `GET /members` | org | Includes removed members (`active: false`) |
| `POST /members` `{email, name, phone?, organiser?}` | org | |
| `PATCH /members/{id}` | org | Any of `email`, `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | org | Frees their future places |
| `GET /trips` (`?past=true`) | member | Upcoming, soonest first, including cancelled |
| `GET /trips/{id}` | member | What you see depends on who you are |
| `POST /trips` `{title, starts_at, places, description?, contacts?}` | org | `contacts`: organiser ids, default you |
| `PATCH /trips/{id}` | org | Any of the fields above |
| `POST /trips/{id}/cancel` `{reason?}` | org | |
| `POST /trips/{id}/signup` `{guest_name?}` | member | Call again with `guest_name` to add a guest |
| `POST /trips/{id}/dropout` `{guest_only?}` | member | `guest_only: true` removes just the guest |
| `POST /trips/{id}/accept` | member | Take a late free place |
| `GET /log` | org | Who did what, and when |
| `GET /mail/failures` | org | Emails not yet delivered |

Organisers may add `"member_id"` to `signup`, `dropout` and `accept` to act for someone.

For whoever builds the screens: every trip has `starts_at` (UTC), `starts_at_local`, `cancelled`,
and `my_booking` (`null`, or `status`, `guest_name`, `guests` and, if waiting, `position`).
Errors are `{"error": "..."}` in plain words that can be shown to the person.

## Email

Each email is saved as a JSON file in `DATA_DIR/outbox/`. Wording is in [`templates/`](templates/).
A failed send is retried hourly for 3 days; the sign-up itself always goes through. Check
`GET /mail/failures` now and then: nobody is emailed about failures.

To use a real mail service, write a class with `send(message)` (a dict with `to`, `subject`,
`body`, `reply_to`, `kind`, `id`, `ref`) that raises an exception on failure and has its own network
timeout. Start with `MAIL_SENDER=yourmodule:YourClass`. Delivery is "at least once": a crash just
after sending can repeat that one email with a real service.

## Looking after it

- **Back up** `DATA_DIR` daily. The database is `club.db` plus `club.db-wal`: stop the server first,
  or use `sqlite3 club.db ".backup copy.db"`. Restoring an old copy loses recent sign-ups and may
  send some emails again.
- There is no monitoring. `GET /health` answers 200 when running; errors are printed to the console.
- Login emails and the outbox contain working login links, so keep `DATA_DIR` private.
- Not handled: payments, eligibility, medical or emergency details, attendance, erasing a
  person's details.

## Code

`clubtrips/bookings.py` holds the rules about places (start there). `trips.py`, `members.py` and
`auth.py` cover what their names say; `web.py` is HTTP and start-up; `mail.py` is the queue and
sender; `db.py` is the schema.
