# Walking club trip bookings

The back end for the club's trip bookings. Members sign up for trips, drop out and join waiting
lists. Organisers set up trips and see who's coming. It uses only the Python 3 standard library
(3.9 or newer).

```
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=secretary@example.org python3 server.py
```

`CONTRACT.md` covers the core endpoints. `ANSWERS.md` records the club's decisions, and the code
follows them.

## Settings

Environment, which says how the service is run:

| Name | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1 (default 8000). |
| `DATA_DIR` | Where everything is kept (default `./data`). |
| `ORGANISER_EMAIL` | The first organiser. Created only when the data folder is new. |
| `AUTH` | `link` (default): emailed login links. `header`: trust the `X-Member-Email` header set by the national login. In that case the service must be reachable **only** through that login system. |
| `MAIL_SENDER` | Unset: write each email as a JSON file in `DATA_DIR/outbox/`. Otherwise, the name of an importable Python module with a `send(message)` function. If it raises an exception, the email is retried. |
| `IMPORT_FILE` | An export file to load into an empty new server. It is ignored if there is already data. |

Club rules, in `DATA_DIR/config.json`. The file is written with the defaults if it's missing.

| Name | Default | |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used for reminders and for every time shown in emails. |
| `reminder_days`, `reminder_hour` | `2`, `9` | One reminder at 09:00 club time, 2 days before. Sent only to people with a place. |
| `late_window_hours` | `24` | Inside this window, freed places are offered to people waiting rather than given out automatically. |
| `guest_limit` | `1` | `0` or `1` guest per member per trip. |
| `login_link_days`, `session_days` | `7`, `90` | How long a login link and a login last. |
| `login_links_per_hour` | `3` | Login links per address per hour. |
| `mail_retry_hours` | `24` | How long a failed email is retried before it's given up. |
| `club_contact` | first organiser | Where replies go when a trip has no contacts. |
| `login_url` | `https://club.example/login` | Start of the login link in emails. |

Changes take effect on restart. If a setting is invalid, the service refuses to start and names
the setting.

## Email wording

There is one file per kind of email in `templates/<kind>.txt`. The first line is
`Subject: ...` and the rest is the body. The placeholders are `{name}`, `{title}`, `{starts_at}`,
`{status}`, `{position}`, `{guest_name}`, `{link}`, `{dropout_instructions}` and `{member_name}`.
If a file is missing or broken, the standard wording in `club/mailer.py` is used and the problem
is written to the log. If you change the standard wording, update both places. A test checks
that they match.

## Endpoints beyond CONTRACT.md

`POST /trips/{id}/accept`, `DELETE /trips/{id}/guest`, `POST /logout`, `POST /logout/all`,
`GET /members`, `GET`/`PATCH /members/me`, `PATCH /members/{id}`, `POST /members/{id}/erase`,
`GET /trips?past=true`, `GET /log` (optionally `?trip_id=`), `GET /mail/failures`, `GET /export`.

An organiser can act for a member on sign-up, drop-out, accept and guest removal by passing
`member_id`. A refused call returns `{"error": "<code>", "message": "<plain sentence>"}`.

## Code layout

| File | What it does |
|---|---|
| `server.py` | Startup: settings, data, import, then serving. |
| `club/service.py` | All the club rules: members, logging in, trips, places, waiting lists, reminders. Start here. |
| `club/api.py` | HTTP routing, who may call what, and the background worker (reminders, mail retries). |
| `club/mailer.py` | Email wording, the mail queue and the swappable sender. |
| `club/db.py` | The SQLite schema (`DATA_DIR/club.db`). |
| `club/transfer.py` | Export and import. |
| `club/config.py`, `club/clock.py` | Settings, and the clock (`DATA_DIR/now.txt` overrides the time). |

Requests run one at a time, each in a single transaction that is committed before the reply is
sent. A confirmed sign-up therefore survives a crash, and in a rush for the last place exactly one
person gets it. Each email is queued in the same transaction and sent straight after the commit.

## Tests

```
python3 -m unittest discover tests
```

The tests start the real server. If the machine won't let them open a port, they call the app
directly instead.

## Running it

- **Backups:** the service makes none. Copy `DATA_DIR` regularly. If you restore an old copy,
  recent sign-ups can be lost and some emails may be sent twice.
- **Errors** go to standard error. Nothing alerts anyone if the service stops.
- **Moving or leaving:** an organiser downloads `GET /export`. Start the new server with
  `IMPORT_FILE` pointing at that file, and copy `config.json` and `templates/` across. Members
  then log in again.
