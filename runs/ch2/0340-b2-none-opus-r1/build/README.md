# Walking club trips — back end

Members sign up for trips, drop out, and join a waiting list when a trip is full. Organisers
set trips up and see who's coming. Members log in with an emailed link. Python 3 standard library
only. `CONTRACT.md` describes the HTTP API.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=chair@example.org python3 server.py
python3 -m unittest discover tests      # end-to-end tests; they start server.py themselves
```

| Variable | Meaning |
|---|---|
| `PORT` | port on 127.0.0.1 (default 8000) |
| `DATA_DIR` | all saved data (default `./data`) |
| `ORGANISER_EMAIL` | first organiser; created on first start, or again if the club ever has no organisers |
| `LOGIN_URL` | base of login links (default `https://club.example/login`) |

## Layout

- `server.py`: reads settings, wires things together, runs the reminder loop and the HTTP server.
- `walkclub/service.py`: all the club's rules. **Start here.**
- `walkclub/http_api.py`: routes and JSON. No rules in here.
- `walkclub/store.py`: saves everything to `DATA_DIR/state.json`. The file is replaced in one step, so a crash can't leave it half-written.
- `walkclub/mail.py`: writes each email as a JSON file in `DATA_DIR/outbox/`.
- `walkclub/clock.py`: current time. If `DATA_DIR/now.txt` exists, its time is used instead of the real one.

## How it behaves

**Logging in.** `POST /login/request` always answers 200, so nobody can use it to find out who is
a member. Only members get an email. A link works once and expires after 1 hour. A session lasts
until `POST /logout` or until the member is removed. Only hashes of links and sessions are stored.

**Places.** People get places in the order they sign up. Everyone after that joins the waiting
list. A place that frees up (someone drops out, places go up, or a member is removed) goes straight
to the first person waiting, who gets an email. Signing up twice just returns your current
status. Signing up or dropping out is refused (409) once a trip is cancelled or has started.

**Organisers.**
- Places can't be reduced below the number of people already going (409). Nobody loses a place
  without being told; ask people to drop out first.
- Changing `starts_at` emails everyone going or waiting. A new reminder will be sent for the new
  time.
- Cancelling emails everyone going or waiting.
- Removing a member deletes their details and logs them out. Their places go to the next people
  waiting.
- The last organiser can't be removed.
- New trips and new times must be in the future.

**Reminders.** Everyone with a place gets one reminder 24 hours before the start
(`REMINDER_BEFORE` in `service.py`). People who get a place after that get theirs straight away.
People on the waiting list don't get one. A background loop checks twice a second, so no request
is needed for a reminder to go out.

**Email kinds** (`kind` in each outbox file): `login`, `reminder`, `going`, `waiting`, `promoted`,
`dropped`, `changed`, `cancelled`.

## Endpoints beyond the contract

- `GET /me`: the logged-in member.
- `GET /members`: all members (organisers only).
- `POST /logout`.
- Every trip also has `places_left`, `waiting_count`, `cancelled` and `my_status`
  (`"going"`, `"waiting"` or `null`), plus `my_position` while you are waiting.
- `PATCH /trips/{id}` replies with the updated trip.
- An error reply looks like `{"error": "<code>", "message": "<text a person can read>"}`.
