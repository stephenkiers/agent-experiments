# Walking club trips

The back end for signing up to club trips: members, trips, waiting lists and
emails. JSON over HTTP, Python 3.9 or later, nothing to install.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Tests: `python3 -m unittest`

The server listens on 127.0.0.1 only and speaks plain HTTP. To put it on the
internet, place it behind a web server that provides HTTPS and limits how often
`/login/request` can be called (the service itself does not, so someone could
otherwise flood a member's inbox).

**Email is not actually sent.** Each message is written to `DATA_DIR/outbox/`
as a JSON file (`to`, `subject`, `body`, `kind`). Something else has to send
them and remove them. Login links point at `https://club.example/login`; change
`LOGIN_URL` in `club/config.py` to the real site.

Back up `DATA_DIR/club.db` (use `sqlite3 club.db ".backup copy.db"`, or stop the
server first). It and the outbox hold personal details.

## The API

Log in with `POST /login/request {"email"}`, then `POST /login {"token"}` with
the token from the emailed link. Send `Authorization: Bearer <session>` with
everything else. Refused requests get a 4xx status and `{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips`, `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | any of `title`, `starts_at`, `places` |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup`, `.../dropout` | member | |

A trip has `id`, `title`, `starts_at`, `places`, `places_taken`, `cancelled`,
`my_status` (`"going"`, `"waiting"` or `null`) and `my_position`. Organisers
also get `going` and `waiting` lists with names and phone numbers from
`GET /trips/{id}`. `GET /trips` includes past and cancelled trips.

## How it behaves

These were our choices; check them with the club. Times are in `club/config.py`.

- A login link works once, for an hour. A login lasts a year.
- Reminders go 24 hours before a trip to people with a place. Someone who gets a
  place later than that is reminded straight away. Moving the date means a new
  reminder.
- The waiting list is first come, first served, and the next person gets a free
  place automatically. Dropping out and rejoining puts you at the back.
- Reducing the places moves the last people to sign up to the front of the
  waiting list, and emails them.
- Once a trip has started or been cancelled, it cannot be changed, joined or left.
- Removing a member takes them off future trips. Past trips still list them.
  Organisers cannot remove themselves, so there is always one.
- `ORGANISER_EMAIL` is only used when there is no organiser yet.
- Emails give times in UTC, so in British Summer Time they read an hour behind
  clock time.
- People are not emailed when they only move up the waiting list.

## Where things are

| File | What is in it |
|---|---|
| `club/trips.py` | sign-ups, the waiting list, reminders |
| `club/members.py`, `club/auth.py` | membership and login |
| `club/notices.py` | the wording of every email |
| `club/web.py` | routes and permissions |
| `club/db.py` | the database tables |
| `club/mail.py` | the outbox |
| `club/app.py` | start-up and the timer |
