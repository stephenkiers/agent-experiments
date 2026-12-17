# Walking club trips service

The back end for trip sign-ups, waiting lists, login links and trip mail. It uses
only the Python 3 standard library. `REQUEST.md`, `CONTRACT.md` and `ANSWERS.md` say
what the club asked for.

## Running

    PORT=8080 DATA_DIR=./data ORGANISER_EMAIL=chair@example.org python3 server.py

| Environment | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1 (required). |
| `DATA_DIR` | Where everything is saved (default `./data`). Created if it is missing. |
| `ORGANISER_EMAIL` | The club's first organiser. Needed on first start. |
| `MAIL_SENDER` | Python module with a `send(message)` function. If you leave it unset, mail goes to the outbox (see below). |
| `AUTH` | `link` (default: emailed login links) or `header` (trust `X-Member-Email` from the national login system). |
| `IMPORT_FILE` | An export file to load into an empty new server. |

`GET /health` answers `{"ok": true}` once the server is ready. Errors go to the
running log (stderr). If a setting is bad, the service will not start and the
message names the setting.

## Club settings: `DATA_DIR/config.json`

Every setting is optional. A change takes effect after a restart.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time zone. Times in mail are shown in it, 24-hour. |
| `club_contact` | first organiser | Where replies go when a trip has no contacts. |
| `late_window_hours` | `24` | In this many hours before a trip, a freed place is offered to the waiting list rather than handed out automatically. |
| `reminder_days` | `2` | How many days before a trip the reminder goes. |
| `reminder_hour` | `9` | The hour (0–23, club time) the reminder goes. |
| `guest_limit` | `1` | Guests per member per trip (0 or 1). |
| `login_link_days` | `7` | How many days a login link works. |
| `session_days` | `90` | How many days a login lasts. |
| `login_links_per_hour` | `3` | Login links per address per hour. |
| `mail_retry_hours` | `24` | How long failed mail is retried before it is given up. |

An unknown setting (a typo, for example) also stops the service from starting.

## Mail

* Each message is a dict with `to`, `subject`, `body`, `kind` and, on trip mail,
  `reply_to` (a list of addresses). By default each one is written as a JSON file in
  `DATA_DIR/outbox/`.
* **Wording.** `templates/<kind>.txt` holds the wording. The first line is
  `Subject: ...` and the body follows. The placeholders are `{name}`, `{title}`,
  `{starts_at}`, `{status}`, `{position}`, `{guest_name}`, `{link}`,
  `{dropout_instructions}` and `{member_name}`. Write `{{`/`}}` for a literal brace.
  If a file is broken, the built-in wording is sent instead and the log says why.
* **Failures.** Mail is saved together with the change that caused it, then sent.
  If sending fails, the mail is retried for `mail_retry_hours`. Organisers can
  see failed mail at `GET /mail/failures`.

## Data and backups

Everything is kept in `DATA_DIR/state.json`. Each change is written to a new file,
flushed to disk and then swapped in, so a confirmed change survives a crash. All
changes go through one at a time. The service makes no backups of its own, so copy
`DATA_DIR` regularly.

## Logging in and members

* `POST /login/request` always answers 200 `{}`. Only a current member gets a
  link, and at most `login_links_per_hour` links go to one address an hour.
  A link works as often as needed for `login_link_days`; a newer link does not
  cancel older ones. `POST /logout` signs out one device, `POST /logout/all`
  every device.
* With `AUTH=header` the login calls answer 404, and `X-Member-Email` must be a
  current member's address. Only expose the service through that login system.
* Organisers manage members at `/members` (see `club/features/membership.py`).
  Switching a member off (`DELETE /members/{id}`) logs them out at once and
  stops their links; adding the address again brings the old record back.
  `POST /members/{id}/erase` wipes name, address and phone; the member then
  shows as "Former member". The last organiser cannot be demoted or switched off.
* `GET /log` (organisers) lists every recorded action, oldest first, as
  `{"at", "by", "action", "member", "trip_id"}` with people shown by address.

## Trips

* Organisers create trips with `POST /trips` `{"title", "starts_at", "places"}`
  and change them with `PATCH /trips/{id}` (any of `title`, `starts_at`,
  `places`, `contacts`). A start must be in the future and places at least 1.
  Started or cancelled trips cannot be changed or cancelled.
* Lowering places never takes anyone off: the trip is left over-full.
* `contacts` is a list of organisers' member ids, starting as the trip's
  creator. Trip mail has `reply_to` set to their addresses, or to `club_contact`
  if there are none. A switched-off or demoted organiser leaves every trip's contacts.
* A new start time is emailed (`time_changed`) to everyone going and waiting; a
  cancellation (`POST /trips/{id}/cancel`) is emailed (`cancelled`) to them too.
  A title change sends nothing. Cancelled trips stay listed with `cancelled: true`.
* `GET /trips` lists trips that haven't started, soonest first; `?past=true`
  adds started ones. `GET /trips/{id}` gives one trip. Organisers also see
  `waiting_count` and, on one trip, `going` and `waiting` with phones. A member
  with a place sees `going` as short names ("Mary O. + guest"). Everyone sees
  their own `me` status: `going`, `waiting` (with `position`), `offered` (with
  `position`: a place is on offer they can accept now) or `none`.

## Bookings

Rules and endpoints are documented in `club/features/bookings.py`; the
waiting-list rules themselves are in `club/bookings.py`.

* `POST /trips/{id}/signup` `{}` or `{"guest_name": "Sam"}`,
  `POST /trips/{id}/dropout`, `POST /trips/{id}/accept` and
  `DELETE /trips/{id}/guest` all answer `{"status": "going"}`,
  `{"status": "waiting", "position": n}` or `{"status": "none"}`. An
  organiser acts for a member by adding `"member_id"`; the member is emailed.
* Repeats are harmless: signing up again shows your status, dropping out of a
  trip you are not on answers `{"status": "none"}`, and removing a guest you
  don't have changes nothing.
* The waiting list is strictly first come, first served. A free place goes to
  the first person waiting who fits; someone with a guest needs two places, so
  they are passed over (keeping their spot) until two are free together.
* Within `late_window_hours` of the start, freed places are not handed out.
  Everyone waiting who fits is emailed an offer (`offer`), and the first to
  `accept` gets it; anyone later gets 409 `place_gone` and keeps their spot.
  A newcomer only takes a free place straight away if nobody waiting fits it.
  The trip's contacts get a `contact_notice` whenever someone gains or gives up
  a place in this window.
* Nobody, organisers included, goes over the limit: raise `places` first.
  Raising places, moving the start time and switching a member off all pass
  freed places on by these rules.
* Adding a guest later is a second sign-up with `guest_name`; on a full trip it
  is refused (409 `trip_full`) and the booking stays as it was. With
  `guest_limit` 0 a guest is refused (409 `guest_limit`).
* Refusals: 409 `trip_started` once the trip has started, 409
  `trip_cancelled` on a cancelled trip.
* Every sign-up, drop-out, acceptance and guest change is in `GET /log`.
* Mail kinds: `signup`, `waiting`, `promoted`, `offer`, `dropout`, `guest`,
  `contact_notice`. Other features can react to `PLACE_GAINED` and
  `PLACE_LOST` (see `club/events.py`); reminders use them.

## Reminders

* Everyone with a place gets one reminder (`reminder`), `reminder_days` before
  the trip at `reminder_hour` club time, saying how to drop out. People waiting
  get none.
* Someone who gains a place after that time (sign-up, moved up, accepted offer)
  gets it at once. Dropping out and rejoining for the same start time sends no
  second one; a new start time sends everyone going a fresh one (at once if its
  reminder time has passed).
* Nothing goes once a trip has started or for a cancelled trip. A reminder or
  place offer still unsent at the start is not sent; if it had been failing, it
  is given up then and stays on `GET /mail/failures`.
* Each reminder is sent exactly once, restarts included: one that fell due while
  the server was down goes as soon as it starts. (As with all mail, a crash in
  the instant between handing it to the mail service and recording that can
  send it twice.)
* If the settings put the reminder at or after the start (e.g. `reminder_days`
  0 and a trip starting before `reminder_hour`), there is no reminder.

## Moving house: export and import

* `GET /export` (organisers) returns everything as one JSON file:
  `format_version` (1), `members` (switched-off and erased ones included),
  `trips` (with `contacts`, `going`, `waiting` in queue order, and which
  reminders were sent), the organiser `log`, and `mail_failures` with their
  full text. The exact shape is in `club/transfer.py`.
* Left out: login links, sessions, settings (`config.json`) and email wording
  (`templates/`), mail that is simply waiting to go, and failed login emails.
  Copy `config.json` and `templates/` across yourself; members log in again.
* To start a new server from it, point `IMPORT_FILE` at the file and start
  with an empty (or new) `DATA_DIR`. Everything is checked first; if anything
  is wrong the service does not start and says what. No mail is sent: imported
  failures are kept on the list as they were but not retried, and reminders
  and offers already sent are not repeated. Reminders still to come go as normal.
* If `DATA_DIR` already has data, `IMPORT_FILE` is ignored (and the log says
  so), so leaving it set does no harm and an import never overwrites anything.

## Code map

| Path | What it does |
|---|---|
| `club/main.py` | Start-up. |
| `club/app.py` | Wires the shared services together. |
| `club/features/` | Endpoints and job handlers, one module per feature, listed in `features/__init__.py`. |
| `club/http.py` | Routing, JSON bodies and the refusal format. |
| `club/errors.py` | The agreed error codes and their statuses. |
| `club/auth.py` | Login links, the link throttle, sessions and header login. |
| `club/store.py` | Crash-safe storage. |
| `club/jobs.py` | Background runner for timed work. |
| `club/clock.py` | `now.txt` clock and club-time formatting. |
| `club/config.py` | Settings. |
| `club/mail/` | Templates, senders, and the retrying queue. |
| `club/members.py` | Member record helpers (names, "Former member", last-organiser check). |
| `club/trips.py` | Trip records, bookings layout, contacts/`reply_to`, and the trip reply shape. |
| `club/bookings.py` | The waiting-list rules (who gets a free place). |
| `club/actionlog.py` | The append-only organiser log behind `GET /log`. |
| `club/events.py` | Hooks one feature uses to react to another (e.g. a member switched off). |
| `club/transfer.py` | The export file's shape, and checking and loading it on import. |
| `club/validate.py` | Request-field checks. |

Tests: `python3 -m unittest discover -s tests -t .`
