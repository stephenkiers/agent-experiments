# Walking club trips: back end

A small JSON-over-HTTP service for the club's trips. Members log in with an
emailed link, sign up for trips, drop out, and wait in a queue when a trip is
full. Organisers add members, set up trips, and see who's coming. Python 3
standard library only; no database and no mail server.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests      # run the tests
```

`CONTRACT.md` describes the HTTP interface that the screens depend on. This
file covers everything else.

## Layout

| File | What it does |
|---|---|
| `server.py` | Reads the environment, creates the first organiser, and starts the HTTP server and the reminder thread. |
| `clubtrips/service.py` | **The club's rules.** All decisions about places, the waiting list and emails are here. |
| `clubtrips/api.py` | Routes, JSON encoding, authentication, and the background scheduler. |
| `clubtrips/store.py` | Keeps the state in memory and saves it to `DATA_DIR/club.json` after every change. |
| `clubtrips/mailer.py` | Writes each email as a JSON file in `DATA_DIR/outbox/`. |
| `clubtrips/clock.py` | Gives the current time (from `DATA_DIR/now.txt` if that file exists) and parses times. |
| `tests/test_server.py` | End-to-end tests. They start `server.py`. Where local ports are blocked, they run the same app in-process. |

Each request runs in a single transaction. If a request fails half-way,
nothing is saved and no email is sent. A request that succeeds is saved to
disk before its emails go out.

## Calls besides those in CONTRACT.md

- `POST /logout`: ends the current session.
- `GET /me`: your own member record.
- `GET /members` and `GET /members/{id}`: organisers only (anyone can read their own record).

Every trip reply also includes these fields:
- `status`: `open`, `started` or `cancelled`;
- `waiting_count`;
- `my_status`: `going`, `waiting` or `null`;
- `my_position`, but only when you are waiting.

## Decisions made where the request was silent

**Logging in**
- A login link works once and expires after 24 hours. Sessions last until you
  log out or the member is deleted.
- `POST /login/request` answers 200 for any well-formed address, so the
  reply never shows who is a member. Unknown addresses get no email.
- Only hashes of tokens and sessions are stored, so a copy of `club.json`
  can't be used to log in.

**Signing up**
- Any logged-in person can sign up, organisers included. Signing up twice
  just reports where you already stand.
- Sign-up and drop-out close when the trip starts. Once a trip is cancelled
  or has started, nothing about it can be changed.
- When a place frees up, the first person waiting gets it automatically and
  is emailed (`place_offered`). There is no "offer and accept" step.

**Organisers changing trips**
- Trips must be created with a start time in the future. When a trip is
  moved, the new time must also be in the future.
- If `places` is raised, people on the waiting list are moved up.
- If `places` is lowered below the number going, the most recent sign-ups
  lose their place. They go to the *front* of the waiting list in their
  original order and are emailed (`place_lost`).
- When a trip's title or time changes, everyone going or waiting is emailed
  (`trip_changed`). A new time also means a new reminder.
- Cancelling emails everyone going or waiting (`trip_cancelled`). The trip
  stays in the list with `status: "cancelled"`.

**Members**
- Email addresses are unique and case-insensitive. New members get a
  `welcome` email that explains how to log in.
- Deleting a member removes their record, their sessions and their places on
  every trip. Anyone waiting behind them moves up. The last organiser can't
  be deleted.
- `ORGANISER_EMAIL` is used only when the data folder is first created. That
  account starts with the name "Organiser".

**Reminders**
- Each person with a place gets one `reminder` email 24 hours before the
  start. Anyone who gets a place later than that is reminded straight away.
- People on the waiting list get no reminder.
- A background thread checks four times a second, so reminders go out well
  within 2 seconds of the time being reached, even when no requests come in.

## Emails (`kind` values)

| kind | sent when |
|---|---|
| `login` | a login link is requested |
| `welcome` | an organiser adds a member |
| `signed_up` / `waiting_list` | you sign up and get a place / join the queue |
| `dropped_out` | you drop out |
| `place_offered` | you move up from the waiting list |
| `place_lost` | places were reduced and you lost yours |
| `trip_changed` / `trip_cancelled` | a trip you're on changes / is cancelled |
| `reminder` | 24 hours before a trip you have a place on |

Outbox file names sort in the order the emails were sent. To deliver them for
real, have a small job send each file and then delete it.

## Limits worth knowing

- All state is held in one JSON file and rewritten on every change. This is
  plenty for a few hundred members. For much larger use, switch to `sqlite3`.
- There is no HTTPS. Run the service behind a reverse proxy.
