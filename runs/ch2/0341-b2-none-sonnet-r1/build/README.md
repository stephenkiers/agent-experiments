# Walking club trip sign-ups

The back end for members to sign up for trips, drop out and join waiting lists,
and for organisers to manage trips and members. Python 3 (3.9 or later), standard
library only.

## Running

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. `ORGANISER_EMAIL` creates the first organiser, and
is ignored once the club has one. `LOGIN_URL` (default
`https://club.example/login`) is the page login links point to.

Tests: `python3 -m unittest discover tests` (takes under a minute).

## Before real use

- **Email is not sent.** Each message is written to `DATA_DIR/outbox/` as JSON
  (`to`, `subject`, `body`, `kind`). Something has to send these and delete them.
- **HTTPS.** Put a reverse proxy in front; do not expose this server directly.
- **Backups.** Everything is in `DATA_DIR`. It holds personal details and live
  login links, so keep it private. Copy `club.db` with `sqlite3 club.db ".backup copy.db"`
  or while the server is stopped.
- Times are stored and written in emails as UTC.

## API

JSON in and out. A refused call returns a 4xx status and `{"error": "..."}`.
Every call except the first three needs `Authorization: Bearer <session>`.

| Call | Who | Body and reply |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `{"email"}`; always 200 for a well-formed address |
| `POST /login` | anyone | `{"token"}` → `{"session", "member_id", "organiser"}` |
| `POST /logout` | member | ends this session |
| `GET /members` | organiser | → `{"members": [{"id", "email", "name", "phone", "organiser"}]}` |
| `POST /members` | organiser | `{"email", "name", "phone", "organiser"}` → 201 `{"id"}` |
| `DELETE /members/{id}` | organiser | |
| `POST /trips` | organiser | `{"title", "starts_at", "places"}` → 201 `{"id"}` |
| `PATCH /trips/{id}` | organiser | any of `title`, `starts_at`, `places` |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /trips` | member | → `{"trips": [trip]}`, earliest first, including past and cancelled |
| `GET /trips/{id}` | member | → trip; organisers also get `going` and `waiting` |
| `POST /trips/{id}/signup` | member | → `{"status": "going"}` or `{"status": "waiting", "position"}` |
| `POST /trips/{id}/dropout` | member | |

A trip is `{"id", "title", "starts_at", "places", "places_taken", "cancelled",
"my_status", "my_position"}`. The last two describe the caller and are `null` if
they are not signed up.

## Rules the club should know

These were not specified, so change them if the club wants something else.

- A login link works once, for an hour. A session lasts 180 days. Nobody can hold
  more than five unused links at a time.
- A free place goes to the first person waiting, automatically, and they are emailed.
- If places are cut, the last to sign up move to the head of the waiting list.
- A reminder goes to those with a place 24 hours before the start, or at once to
  someone who gets a place later than that.
- Signing up twice changes nothing. A trip that has started or been cancelled
  cannot be changed, joined or left.
- Removing a member takes them off future trips. Their name stays on past ones.
- There is always at least one organiser.

## Code

`server.py` starts `club/`: `web.py` (HTTP and permissions), `accounts.py`
(members and logins), `trips.py` (trips, waiting list, reminders), `messages.py`
(email wording), `store.py` (SQLite and outbox), `reminders.py` (background
thread), `clock.py`, `validate.py`.

## Not there yet

- There is no call to edit a member. The first organiser is named "Organiser"
  with no phone number; to fix that, add a second organiser, have them remove the
  first, and add the first again with their details.
