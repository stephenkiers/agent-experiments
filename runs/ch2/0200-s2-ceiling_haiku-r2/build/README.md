# Walking club sign-up service

The back end for trip sign-ups: members sign up, drop out and wait for places; organisers set
trips up and see who is coming. It is the server only. The screens are built on top of the JSON
calls described in `CONTRACT.md`.

Standard library only. Tested on Python 3.14.

## Running it

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py
curl http://127.0.0.1:8000/health
```

The server listens on 127.0.0.1 only. If it cannot start it prints one line starting with
`Cannot start:` and exits with status 1.

### Environment

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on. Default 8000. |
| `DATA_DIR` | Folder for everything the server saves. Default `data/` beside `server.py`. |
| `ORGANISER_EMAIL` | The club's first organiser. Made an active organiser at every start. Required unless the data already has one. |
| `AUTH` | `link` (default): members log in with an emailed link. `header`: the caller is the member named in the `X-Member-Email` header, and link requests are refused. |
| `MAIL_SENDER` | Name of an importable Python module with `send(message)`. Default: write each mail to `DATA_DIR/outbox/`. |
| `IMPORT_FILE` | An export file to load when `DATA_DIR` holds no club data yet. Ignored (with a warning) otherwise. |

### Files in DATA_DIR

- `config.json` (optional): the club's values, read at start. Keys, with defaults:
  - `club_name` ("The club")
  - `timezone` ("Europe/London"): an IANA zone name. Times in mail and in replies are in this zone.
  - `reminder_days` (2) and `reminder_hour` (9): the reminder goes at this hour, local time, on the
    day that many days before the trip.
  - `late_window_hours` (24): the last hours before a trip, when freed places are announced to
    everyone rather than moved up.
  - `guest_limit` (1): 0 turns guests off; 1 allows one guest per booking. Other values are refused.
  - `empty_place_alert_hours` (6): when the organisers are told a place is still empty.
  - `claim_hours` (24): how long a single place offered to a waiting pair is held.
  - `club_contact` (none): an email address used for replies when a trip has no contacts left.
  - `site_url` ("https://club.example"): the address the login links are built on.

  A bad value stops the server from starting. An unknown key is ignored with a warning.
- `state.json`: everything the club owns. Written after every change, before the reply is sent.
- `now.txt` (optional): if present, the time written in it (ISO 8601, UTC) is the current time.
  It is read on every call, so rewriting it moves the clock.
- `outbox/`: one JSON file per email, with `to`, `subject`, `body`, `kind` and `reply_to`.

### Templates

Mail wording is in `templates/`, one file per kind of mail. The first line is `Subject: ...`, then
a blank line, then the body. `$name` places a value such as `$trip_title`, `$starts_local`,
`$link` or `$position`. Templates are read at start, so restart after editing them.

## Export and import

`GET /export` (organiser) returns the whole club as one JSON document: members, trips, places,
waiting order, the organisers' log and failed mail. Logins and sessions are not included, so
members request a new link on the new server.

To start a new server from an export, start it with `IMPORT_FILE` pointing at the file and an
empty `DATA_DIR`.

## Mail that fails to send

If the sender raises, the action still succeeds. The message and the error are kept, and
`GET /mail/failures` (organiser) lists them.

## Calls

The full list of calls is in `CONTRACT.md`. The ones this build adds, named in the decision record:

- `POST /trips/{id}/accept` with `{}`: take a place that is on offer to you.
- `GET /trips?past=true`: include trips that have started.
- `GET /log` (organiser): who did what, and when, for changes made for someone else or to a trip.
- `GET /mail/failures` (organiser).
- Sign-up and drop-out take `member_id` from an organiser to act for a member. Sign-up takes
  `guest_name`.
- `PATCH /trips/{id}` takes `contacts`: a list of organisers' member numbers.

## Tests

```sh
python3 -m unittest discover -s tests
```

The tests build the real service from a scratch `DATA_DIR`, move the clock through `now.txt`, and
send requests through the real HTTP handler. One test sends raw HTTP over a socket pair. They do
not open a TCP port.

## Layout

- `server.py`: entry point.
- `club/app.py`: start-up checks and the housekeeping timer.
- `club/service.py`: the operations, who may call them, and the mail they cause.
- `club/rules.py`: places, queues, offers, reminders and alerts. No I/O.
- `club/web.py`: routes and JSON.
- `club/storage.py`, `club/mail.py`, `club/config.py`, `club/clock.py`: the parts they need.

## Choices where the decision record was silent

- Times are stored and accepted in UTC. Times the service returns are in the club's zone, with its
  offset (decision A1).
- A link request that is not a valid email address gets a 400. Any valid address gets the same
  reply whether or not it belongs to a member.
- Organisers may sign up and drop out for themselves too.
- An offer of a single place to a waiting pair holds that place. If the pair do not accept in time,
  they go to the back of the queue and the next pair is offered it.
- In the late window, a waiting member who accepts a place with a guest, when only one place is free,
  takes the place without the guest.
- Each contact of a trip gets its own alert email, because each email has one recipient.
- Members are emailed when they are signed up, moved up, offered a place, dropped, removed from a
  trip, when the trip changes or is cancelled, and when a place they were told about has gone.
- Removing the last active organiser is refused.
- Trips must have at least one place. Start times without a zone are taken as UTC.
- The timer runs every half second. Every request also carries out any due work first.
