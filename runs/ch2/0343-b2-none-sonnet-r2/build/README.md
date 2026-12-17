# Walking club trips

Back end for booking places on club trips: sign-ups, waiting lists, login by
emailed link, change notices and reminders. Python 3 standard library only.

## Running

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Tests (they start the server on a free local port): `python3 -m unittest`

The server listens on 127.0.0.1 only. To put it online, run it behind a web
server or proxy that provides HTTPS.

## Before real use

- **Email is not sent.** Each message is written as a JSON file in
  `DATA_DIR/outbox/`. Something must send those, or `club/mail.py:deliver` must
  be changed to. Treat the folder as private: it contains working login links.
- **Login links** point to `https://club.example/login` (`club/auth.py`). Change
  this to the address of the screens, which pass the token to `POST /login`.
- **No rate limit** on `POST /login/request`. Add one at the proxy, so nobody
  can flood a member's inbox.
- **Back up** `DATA_DIR/club.db` (with the server stopped, or using
  `sqlite3 club.db ".backup copy.db"`).
- If `DATA_DIR/now.txt` exists it replaces the real time. It is for tests only.

## API

JSON in and out. Every call except `/health`, `/login/request` and `/login`
needs `Authorization: Bearer <session>`. Refusals are a 4xx with
`{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | member | |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips`, `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | any of `title`, `starts_at`, `places` |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup`, `.../dropout` | member | |

Trips also carry `cancelled`, and the caller's own `my_status` (`going`,
`waiting` or null) and `my_position`. Organisers additionally see `going` and
`waiting`, with names and phone numbers.

## How it behaves

These were not specified, so check they suit the club.

- Organisers are members too and can sign up.
- The waiting list is strictly first come, first served. A freed place goes to
  the next person automatically, even shortly before the trip.
- Reducing places moves the last to join back to the head of the waiting list.
- Cancelled or started trips cannot be changed, joined or left. Cancelling
  cannot be undone. Past and cancelled trips stay in the list.
- Reminders go 24 hours before the start, to those with a place. Anyone who gets
  a place later than that is reminded straight away. Moving a trip sends a new
  reminder when due.
- Emails are sent for: being added or removed, signing up, joining the waiting
  list, dropping out, getting or losing a place, and a trip changing or being
  cancelled.
- Times in emails are shown in UTC.
- Removing a member frees their upcoming places and erases their email and
  phone. Their name stays on past trips. The last organiser cannot be removed.
- A member's details cannot be edited; remove and add them again (this loses
  their places on upcoming trips).
- `ORGANISER_EMAIL` is used only when the club has no organiser.
- Login links work once, for an hour. Sessions end after 180 days unused.

## Code

| File | Contents |
|---|---|
| `club/web.py` | routes, permissions, start-up, the reminder timer |
| `club/trips.py` | trips, the queue, reminders and their emails |
| `club/members.py`, `club/auth.py` | members; login links and sessions |
| `club/store.py` | database schema and transactions |
| `club/mail.py` | the outbox |
| `club/validate.py`, `club/clock.py` | input checks; time |
