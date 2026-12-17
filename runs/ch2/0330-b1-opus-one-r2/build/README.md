# Walking club trips: back end

This is a small JSON-over-HTTP service. Members sign up for trips with limited places, drop
out, and join a waiting list when a trip is full. Organisers set up trips and see who's coming.
It uses only the Python 3 standard library (3.9 or newer).

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=secretary@example.org python3 server.py
python3 -m unittest discover -s tests -v      # run the tests
```

`CONTRACT.md` lists the core endpoints. `ANSWERS.md` records the club's decisions, and the code
follows them.

## Settings

Environment variables control how the service runs:

| Variable | Meaning |
|---|---|
| `PORT` | The port to listen on, on 127.0.0.1. Required. |
| `DATA_DIR` | Where everything is saved. Defaults to `./data`. |
| `ORGANISER_EMAIL` | The first organiser. This is only used on the very first start. |
| `MAIL_SENDER` | The name of an importable Python module with `send(message)`. If unset, each email is written to `DATA_DIR/outbox/`. |
| `AUTH` | `link` (the default) sends emailed login links. `header` trusts the `X-Member-Email` header set by the national login. In that mode the service **must only** be reachable through that login system. |
| `IMPORT_FILE` | An export file that fills a brand-new, empty server. If data already exists, the file is ignored. |

`DATA_DIR/config.json` holds the club's rules. If the file is missing, it is created with these defaults:
`late_window_hours` 24, `reminder_days` 2, `reminder_hour` 9, `timezone` "Europe/London",
`club_contact` null (meaning the first organiser), `guest_limit` 1 (0 or 1), `login_link_days` 7,
`session_days` 90, `login_links_per_hour` 3, `mail_retry_hours` 24.

If a setting is invalid or unknown, the service refuses to start and names the setting.
Changes to settings or email wording take effect after a restart.

## Email wording

Each kind of email has its own file in `templates/` (`login`, `reminder`, `signup`, `waiting`,
`promoted`, `offer`, `dropout`, `guest`, `time_changed`, `cancelled`, `contact_notice`).
The first line is `Subject: ...`, followed by a blank line and then the body. The available `{placeholders}` are
listed at the top of `club/templates.py`. If a file is broken, the standard wording is sent
instead and a note goes in the service log.

A message passed to `MAIL_SENDER` looks like `{"to", "subject", "body", "kind", "reply_to"}`. If `send` raises an
exception, the email is retried for `mail_retry_hours`. Organisers can see failed emails at `GET /mail/failures`.

## Endpoints beyond CONTRACT.md

- `POST /trips/{id}/accept`: in the late window, take a place that's on offer. If someone else
  got there first, the reply is 409 `place_gone`.
- `DELETE /trips/{id}/guest`: remove your guest. Organisers can pass `{"member_id"}`.
  Sign-up takes an optional `guest_name`. Organisers can pass `member_id` to sign-up, drop-out and accept.
- `PATCH /trips/{id}` also takes `contacts` (organiser ids). Trip emails have `reply_to` set to the
  contacts, or to `club_contact` if there are none.
- `GET /trips?past=true` includes past trips. Every trip has `cancelled`, `started`, `contacts`,
  `starts_at_local` and `me` (`{"status": "going"|"waiting"|"offered"|"none", "position", "guest_name"}`).
  Organisers also see `waiting_count`, and on `GET /trips/{id}` they see the full `going` and `waiting` lists.
  A member with a place sees `going` as `[{"name": "Mary O."}, {"name": "John S. + guest"}]`.
- Members: `GET /members`, `PATCH /members/{id}`, `POST /members/{id}/erase` (organisers only),
  and `GET`/`PATCH /members/me` (name and phone).
- `POST /logout` and `POST /logout/all`.
- `GET /log` returns the organiser log. You can filter it with `?member_id=` or `?trip_id=`.
- `GET /export` returns everything as one file, for `IMPORT_FILE`. It leaves out login links, sessions,
  settings and wording.

A refused call gets `{"error": code, "message": sentence}`. The status is 400, 401, 403, 404 or 409.

## How it works

- `server.py` wires everything together and runs a timer every 0.5s. The timer sends reminders,
  hands out places as the clock moves, and retries failed email.
- `club/service.py` holds all of the club's rules. The comment at its top explains how places,
  the waiting list, the late window and reminders work.
- `club/store.py` keeps the state in `DATA_DIR/state.json`. The whole file is rewritten atomically
  after every change, and the change is saved before the reply goes out. A single lock means two people
  going for the last place are handled one at a time.
- `club/mail.py` holds the mail queue. Each email is queued as part of the change that caused it,
  then delivered straight away.
- `DATA_DIR/now.txt`, if it exists, overrides the clock. It is meant for testing.

## Running it

- The service makes no backups. Copy `DATA_DIR` regularly. If you restore an old copy, recent
  sign-ups may be lost and some emails may go out again.
- Errors are written to the service's log on stderr. Nothing alerts anyone if the service stops.
- To move the service to another machine, an organiser downloads `GET /export`. Start the new server with
  `IMPORT_FILE` pointing at that file, and copy `config.json` and `templates/` across. Members then log in again.
