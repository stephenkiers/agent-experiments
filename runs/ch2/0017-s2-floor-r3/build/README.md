# Walking club trips

The back end for club members to sign up for trips. Python 3, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest -v      # tests
```

The server listens on 127.0.0.1 only. To put it on the internet, run it behind a
web server that provides HTTPS.

## Sending the email

The service does not send mail itself. Each message appears as a JSON file
(`to`, `subject`, `body`, `kind`) in `DATA_DIR/outbox/`. Something else needs to
send each file and then delete it. **Until that exists, nobody receives anything.**
Login emails contain working login links, so keep the folder private.

Login links point at `https://club.example/login` (`LOGIN_URL` in
`club/accounts.py`). Change this to the real address of the screens.

## Rules

- **Waiting list:** first come, first served. A free place goes to the next
  person automatically and they are emailed. No email is sent just because
  someone's position in the queue changes.
- **Fewer places:** if places are cut below the number going, the last to sign up
  move to the front of the waiting list and are emailed.
- **Closed trips:** once a trip has started or been cancelled it cannot be
  changed, joined or left.
- **Reminders:** sent 24 hours before the start to everyone going. Anyone who
  gets a place later than that is reminded straight away. Moving a trip sends a
  new reminder for the new time.
- **Emails:** sent for joining, waiting, dropping out, gaining or losing a place,
  a trip being renamed, moved or cancelled, and account changes.
- **Removing a member:** frees their places on coming trips and erases their
  email and phone. Their name stays on past and cancelled trips.
- **Logins:** a link lasts one hour and works once; a session lasts 180 days.
  At most 10 unused links per person at a time.
- **Times** are stored and written in emails as UTC, so in British Summer Time
  (for example) they read an hour behind local time.
- Organisers are members too and can sign up for trips. There is always at least one.
  `ORGANISER_EMAIL` is only used when there is no organiser yet.

## API

Bodies are JSON. Send `Authorization: Bearer <session>` on everything except
`/health` and the two login calls. Refusals are a 4xx with `{"error": "..."}`.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout` | logged in | |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | any of the above |
| `DELETE /members/{id}` | organiser | |
| `GET /trips`, `GET /trips/{id}` | logged in | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | any of the above |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup`, `/dropout` | logged in | |

Trips include `cancelled`, `my_status` (`going`, `waiting` or null) and
`my_position`. Organisers also get `going` and `waiting` from `GET /trips/{id}`.
`GET /trips` lists every trip, past and cancelled ones included, by start time.

The first organiser starts with the name "Organiser" and no phone number; fix
that with `PATCH /members/{id}`.

## Backups

Everything is in `DATA_DIR/club.db` (SQLite). Back it up with
`sqlite3 club.db ".backup copy.db"`, or copy it while the server is stopped.

## Code

| File | What is in it |
|---|---|
| `server.py` | start-up and configuration |
| `club/app.py` | wiring and the reminder timer |
| `club/api.py` | routes, permissions, JSON |
| `club/trips.py` | trips, waiting list, reminders, trip emails |
| `club/accounts.py` | members and logging in |
| `club/validation.py` | input checks |
| `club/db.py` | database schema |
| `club/mail.py`, `club/clock.py`, `club/errors.py` | small helpers |
