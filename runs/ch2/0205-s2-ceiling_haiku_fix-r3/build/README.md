# Walking club trip sign-up: back end

A small JSON-over-HTTP service for a walking club's trips: members sign up, drop out, and
wait when a trip is full; organisers set trips up and see who is coming. Members sign in
with a link sent by email. Python 3.10 or later, standard library only.

```
ORGANISER_EMAIL=you@example.org PORT=8000 DATA_DIR=./data python3 server.py
```

`GET /health` answers 200 once the server is ready. The server listens on 127.0.0.1 only.

## Settings

Environment variables:

| Name | Meaning |
|---|---|
| `PORT` | Port to listen on. Default 8000. |
| `DATA_DIR` | Folder for all data. Default `data/` beside `server.py`. |
| `ORGANISER_EMAIL` | The first organiser. Required when `DATA_DIR` has no club data yet. Created only if the club has no record of that address, so a switched-off organiser is not switched back on at restart. |
| `AUTH` | `link` (default): members sign in with emailed links. `header`: the caller is the member named in the `X-Member-Email` header, and no links are sent. |
| `MAIL_SENDER` | Optional. Name of an importable module with `send(message)`. Replaces the outbox. |
| `IMPORT_FILE` | Optional. An export file to load into an empty `DATA_DIR`. If `DATA_DIR` already has data, it is ignored with a warning. |

`DATA_DIR/config.json` (read at start; every key optional):

| Key | Default | Meaning |
|---|---|---|
| `club_name` | `The Walking Club` | Used in mail. |
| `timezone` | `Europe/London` | IANA zone. Mail times are written in it. |
| `reminder_days` | `2` | Reminder this many days before the trip. |
| `reminder_hour` | `9` | Hour (club time) the reminder goes. |
| `late_window_hours` | `24` | From this long before the start, freed places are not moved automatically. |
| `guest_limit` | `1` | `0` refuses guests. Any value of 1 or more allows one guest per booking. |
| `empty_place_alert_hours` | `6` | Hours before the start when contacts are told a place is still free. |
| `claim_hours` | `24` | How long a held place is offered to one waiting pair before it passes on. |
| `club_contact` | none | Address used for replies when a trip has no contacts left. |
| `public_url` | `https://club.example` | Start of the sign-in link in login mail. |

A bad value, an unknown time zone, a bad import file, or a missing template stops the
server at start with one plain line on stderr and a non-zero exit. Unknown keys are reported
as warnings.

## Clock and timed work

If `DATA_DIR/now.txt` exists, its time (ISO 8601, UTC) is the current time, read on every
use. Reminders, the empty-place alert and held-place deadlines are checked by a background
thread every half second, and also at the start of and after every request.

## Mail

Each message is one JSON file in `DATA_DIR/outbox/` with `to` (one address), `subject`,
`body`, `kind` and `reply_to` (a list). Plain text only. Wording is in `templates/`, one file
per kind: the first line is `Subject: ...`, then a blank line, then the body. `$name`
placeholders are filled in; unknown ones are left as written. Templates are read at start.

If sending fails, the action still succeeds; the failed message is kept and listed by
`GET /mail/failures`. The sign-in link is removed from that kept copy.

## Endpoints

Every refusal is a 4xx with `{"message": "..."}`. Sign-in is `Authorization: Bearer <session>`
(or the `X-Member-Email` header under `AUTH=header`).

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | Same reply for members and strangers. Three requests per address per hour. |
| `POST /login` `{token}` | anyone | Returns `{session, member_id, organiser}`. |
| `GET /members` | organiser | |
| `POST /members` `{email, name, phone, organiser}` | organiser | 201 `{id}`. |
| `PATCH /members/{id}` | organiser | Any of `email`, `name`, `phone`, `organiser`, `active`. |
| `DELETE /members/{id}` | organiser | Switches the member off; frees their future places. |
| `GET /trips` | anyone | Soonest first. `?past=1` includes trips that have started. |
| `POST /trips` `{title, starts_at, places}` | organiser | 201 `{id}`. The creator becomes a contact. |
| `GET /trips/{id}` | anyone | Organisers see names, phones, guests and the waiting list; members see their own state and first names. |
| `PATCH /trips/{id}` | organiser | Any of `title`, `starts_at`, `places`, `contacts` (organiser ids). |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` `{guest_name?, member_id?}` | anyone | `member_id` is for organisers only. |
| `POST /trips/{id}/dropout` `{member_id?}` | anyone | `member_id` is for organisers only. |
| `POST /trips/{id}/accept` | anyone | Takes a place that is offered. |
| `GET /log` | organiser | Who did what for whom, and when. |
| `GET /mail/failures` | organiser | |
| `GET /export` | organiser | The whole club as one JSON document, loadable with `IMPORT_FILE`. |

## How places are given

- A free place goes at once to the first waiting booking that fits, so a single goes ahead of
  a pair. If only pairs are waiting for one place, it is held for the first pair, with a
  deadline; if they do not claim it, it passes to the next.
- Inside the late window nothing moves automatically. Everyone waiting is told, and the first
  to accept gets the place. The others are told it has gone.
- A member on the waiting list may not add a guest; they add one once they have a place.

## Layout

- `server.py`: entry point, background timed work.
- `walkclub/app.py`: settings and start-up checks.
- `walkclub/config.py`: `config.json`.
- `walkclub/trips.py`: the rules for places, waiting, offers and reminders.
- `walkclub/service.py`: operations, sign-in, members, mail composition.
- `walkclub/web.py`: routes and HTTP.
- `walkclub/storage.py`: the saved JSON document (written atomically).
- `walkclub/mailing.py`: templates and the outbox sender.

## Tests

```
python3 -m unittest discover -s tests -t .
```

The suite runs the service in-process and drives the HTTP handler with in-memory streams.
One test starts `server.py` and needs permission to listen on a local port.
