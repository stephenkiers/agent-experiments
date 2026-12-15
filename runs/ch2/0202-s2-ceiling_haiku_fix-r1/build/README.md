# Club trips service

The back end for the walking club's trip sign-ups: members sign up, drop out and
join waiting lists; organisers set up trips and see who is coming. It is only the
server. Screens are built on top of the JSON calls in `CONTRACT.md`.

Standard library only. Developed and tested on Python 3.14; it needs Python 3 with `zoneinfo`.

## Running it

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py
```

`ORGANISER_EMAIL` is needed the first time, to make the club's first organiser.
The server prints one plain line and exits non-zero if a setting is wrong.

| Variable | Meaning |
|---|---|
| `PORT` | Port on 127.0.0.1. Default 8000. |
| `DATA_DIR` | Everything saved goes here. Default `./data`. |
| `ORGANISER_EMAIL` | The first organiser. |
| `AUTH` | `link` (default): emailed login links. `header`: trust `X-Member-Email`. |
| `MAIL_SENDER` | A module name with `send(message)`. Default: write `DATA_DIR/outbox/*.json`. |
| `IMPORT_FILE` | A file from `GET /export`, loaded into an empty `DATA_DIR`. |

Clock: if `DATA_DIR/now.txt` exists, its time is "now" (read on every use).

## Layout

- `server.py`: entry point.
- `club/app.py`: reads the environment and builds the club.
- `club/web.py`: routes, JSON, refusals, and the timer thread.
- `club/service.py`: the rules (logins, members, trips, places, offers, reminders, mail).
- `club/config.py`: `DATA_DIR/config.json`, checked at start.
- `club/mail.py`: templates and the sender.
- `club/store.py`: atomic save of `DATA_DIR/state.json`.
- `club/clock.py`: time parsing and `now.txt`.
- `templates/`: the wording of each kind of mail. Edit and restart.
- `DECISIONS.md`: the client's decisions. `CONTRACT.md`: the calls. `REQUEST.md`: the brief.

## Rules worth knowing before changing things

- Every request runs under one lock, and the state is saved before the reply.
  Time-based work (reminders, offers that lapse, the empty-place alert) runs on a
  timer every half second and on every request.
- A free place goes at once to the first waiting booking that fits. If only pairs
  (member plus guest) are waiting, the one free place is offered to them in turn,
  each with `claim_hours` to take it. In the last `late_window_hours` nobody is
  moved up: every waiting person is offered the free places, until the start.
- Reminders go once per person with a place, at `reminder_hour` club time,
  `reminder_days` before the start. They are stored on the booking, so a restart
  or a clock jump does not send them twice.
- Mail is queued in the saved state and handed to the sender after each change. A
  failed send is kept in `GET /mail/failures`; it never fails the request.
- Every mail has `reply_to`: the trip's contacts, or `club_contact` if there are none.
- `GET /export` and `IMPORT_FILE` move the whole club (members, trips, places,
  waiting order, log, failed mail). Sessions and login links are not exported.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The tests run the service in-process through the same request handler the HTTP
server uses, so they open no sockets. `tests/test_club.py` covers the decisions
the client wrote down. The HTTP socket layer itself is a thin wrapper over
`club.web.respond`, and a real server check is `PORT=8000 python3 server.py`.
