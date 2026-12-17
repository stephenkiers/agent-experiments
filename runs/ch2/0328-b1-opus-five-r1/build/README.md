# Walking club trip service

Back end for trip sign-ups, waiting lists and reminders. Python 3 standard library only.
`REQUEST.md`, `CONTRACT.md` and `ANSWERS.md` hold what the club asked for and agreed.

## Running

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py

| Environment | Meaning |
|---|---|
| `PORT` | Port on 127.0.0.1 (default 8000). |
| `DATA_DIR` | Folder for all data (default `./data`); created if missing. |
| `ORGANISER_EMAIL` | The first organiser, created on the very first start. |
| `MAIL_SENDER` | Importable Python module with `send(message)`. Unset: write to `DATA_DIR/outbox/`. |
| `AUTH` | `link` (emailed login links, default) or `header` (trust `X-Member-Email`; only run behind the login system). |
| `IMPORT_FILE` | Export file to fill an empty new server from (ignored once the server has data). |

The club's rules live in `DATA_DIR/config.json`; every key is optional:

| Setting | Default | Allowed |
|---|---|---|
| `timezone` | `"Europe/London"` | a time zone name |
| `late_window_hours` | 24 | 0 or more |
| `reminder_days` | 2 | 0 or more |
| `reminder_hour` | 9 | 0–23, club time |
| `club_contact` | first organiser | an email address |
| `guest_limit` | 1 | 0 or 1 |
| `login_link_days` | 7 | 1 or more |
| `session_days` | 90 | 1 or more |
| `login_links_per_hour` | 3 | 1 or more |
| `mail_retry_hours` | 24 | 0 or more |

A bad or unknown setting stops the server from starting with a message naming it. Settings and
email wording are read at start-up, so restart after changing them.

## Logging in and members

- `POST /login/request` always replies 200 `{}`; only active members are emailed a link. At most
  `login_links_per_hour` requests per address per hour are acted on (members or not).
- A link works any number of times for `login_link_days`; a newer link does not cancel older ones.
  A session lasts `session_days`. `POST /logout` ends one session; `POST /logout/all` ends every
  session and kills every login link (for a lost phone).
- With `AUTH=header` the two login calls answer 404 and logout does nothing.
- Switching a member off (`DELETE /members/{id}`) logs them out at once and kills their links.
  Adding their address again brings back the same record; they need a new link.
  `POST /members/{id}/erase` also wipes name, email and phone; they then show as "Former member".
- The last active organiser cannot be switched off, erased or demoted.
- Every member change is in `GET /log` (organisers only; filter with `?member_id=` or `?trip_id=`).

## Trips

- Organisers create (`POST /trips`), change (`PATCH /trips/{id}`: `title`, `starts_at`, `places`,
  `contacts`) and cancel (`POST /trips/{id}/cancel`) trips. Everyone logged in can read them.
- A start time must be in the future; `places` is a whole number of at least 1.
- A trip that has started or been cancelled can't be changed or cancelled. A cancelled trip can't
  be reopened (create a new one). It stays listed with `cancelled: true`.
- `GET /trips` lists upcoming trips, soonest first. `?past=true` adds trips that have started,
  still in date order.
- Lowering `places` below the number going leaves the trip over-full. Nobody loses their place.
- `contacts` are the organisers who get replies to the trip's mail (`reply_to`). It starts as the
  trip's creator and can only hold current organisers. Organisers who are switched off or demoted
  are removed. With no contacts, replies go to `club_contact`, or else to the longest-standing
  current organiser.
- Cancelling emails everyone going or waiting (`cancelled`). A new start time emails them the new
  time (`time_changed`). A new title, places or contacts sends nothing.
- Every create, change and cancel is in `GET /log`.
- Each trip has `id`, `title`, `starts_at`, `places`, `places_taken` (guests count), `cancelled`,
  `contacts` (`[{"member_id", "name"}]`) and `me` (`{"status"}`, plus `position` when waiting).
  Organisers also see `waiting_count`. In `GET /trips/{id}`, organisers see `going` and `waiting`
  with names, phones and `guest_name`. A member with a place sees `going` as short names
  (`[{"name": "Mary O."}, {"name": "John S. + guest"}]`). Other members see no list.

## Booking

| Call | Body | Does |
|---|---|---|
| `POST /trips/{id}/signup` | `{}` or `{"guest_name"}` | Signs up, or adds a guest to an existing booking. |
| `POST /trips/{id}/dropout` | `{}` | Takes the member (and guest) off the trip or waiting list. |
| `POST /trips/{id}/accept` | `{}` | Takes a place offered in the late window. |
| `DELETE /trips/{id}/guest` | `{}` | Removes the guest; the member keeps their place or spot. |

Each replies `{"status": "going"}`, `{"status": "waiting", "position": n}` or `{"status": "none"}`.
Repeating a call just shows where the member stands (dropping out of a trip you are not on is fine).
An organiser acts for someone by adding `"member_id"`; the member is emailed and the log shows who.

- A guest takes a place, and member and guest always go or wait together. At most `guest_limit`
  guests per member (refused with `guest_limit`); adding a guest to a full trip is refused (`trip_full`) and the
  booking stays as it was. Nobody, organisers included, is put over the limit: raise `places` first.
- The waiting list is first come, first served. Outside the late window, freed or added places go
  automatically to the next people who fit; someone with a guest who needs two places when one is
  free is passed over but stays first in line. A newcomer only takes a free place nobody waiting
  can use.
- In the last `late_window_hours`, freed places are not handed out. Everyone waiting who fits is
  emailed an offer (`offer`, once per offer) and sees `me.status` `"offered"`; the first to accept
  gets it and later accepts get `place_gone`. A newcomer joins the end of the list and can accept
  too. The trip's contacts get a `contact_notice` whenever a place is freed or taken in this window.
- Once a trip has started, booking calls are refused (`trip_started`); on a cancelled trip,
  `trip_cancelled`. Offers end at the start.
- A switched-off member's places on upcoming trips are passed on; they get no email.
- Members are emailed about every change to their own booking: `signup`, `waiting`, `promoted`
  (also after accepting), `dropout`, `guest`, `offer`. Every sign-up, drop-out, acceptance and guest
  change is logged; automatic promotions are not.

## Reminders

- Everyone with a place gets one `reminder` email `reminder_days` before the trip's date at
  `reminder_hour` club time (by default 09:00 two days before), saying how to drop out. People
  waiting get none.
- Someone who gets a place after that time (late sign-up, promotion, accepting an offer) is
  reminded at once. Dropping out and rejoining for the same start time sends no second reminder.
- When the start time changes, those going get a fresh reminder for the new time, at once if its
  reminder time has passed. An undelivered reminder for the old time is withdrawn.
- Each reminder is sent exactly once, restarts included: one that fell due while the server was
  down goes out on start-up. A changed `reminder_days` or `reminder_hour` applies to every
  upcoming trip after a restart.
- Nothing is sent once a trip has started or to a cancelled trip. Reminders and late-window offers
  still undelivered at the start are dropped; a failing one stops being retried and is shown as
  given up in `GET /mail/failures`. Cancelling also withdraws undelivered reminders and offers.
- If the reminder time would be at or after the start (only possible with `reminder_days` 0), that
  trip gets no reminder.

## Moving to a new server

1. An organiser saves `GET /export`: one JSON file with `format_version` (1), `members` (switched-off
   and erased ones too), `trips` (with `contacts`, `going`, the ordered `waiting` list and which
   reminders have gone), the organisers' `log`, and `mail_failures`. See `club/transfer.py` for
   every field.
2. It leaves out login links, sessions, settings and email wording, and login emails are never
   in it. Copy `config.json` and `templates/` across by hand.
3. Start the new server with an empty `DATA_DIR` and `IMPORT_FILE` pointing at the file. It is
   checked in full first; if anything is wrong the server refuses to start, says what, and saves
   nothing. `ORGANISER_EMAIL` is not needed: the organisers come from the file.
4. Members, trips, places, the waiting order, the log and failed mail come back exactly, ids
   included. No email is sent by the import: reminders and offers already sent are not repeated,
   and imported failed mail is listed but not retried. Members ask for a new login link.
5. `IMPORT_FILE` never overwrites anything: once the server has data it is ignored, so it is safe
   to leave set.

## Email wording

`templates/<kind>.txt`: the first line is `Subject: ...`, then a blank line, then the body.
Placeholders: `{name}`, `{title}`, `{starts_at}`, `{status}`, `{position}`, `{guest_name}`, `{link}`,
`{dropout_instructions}`, `{member_name}`. If a file is broken, the standard wording is sent and the
problem is written to the log.

## Running it day to day

- Errors go to the server's standard error. Nobody is alerted automatically.
- The service makes no backups. Copy `DATA_DIR` regularly; restoring an old copy may lose recent
  sign-ups or send some emails again.
- All data is in `DATA_DIR/state.json`, which is replaced in one step on every change, so a crash
  never leaves it half-written.

## For developers

Code is in `club/`; each module's docstring explains it. In short:

- `app.py` wires everything together. New endpoints go in a module with `register(router)`,
  listed in `ROUTE_MODULES`. Timed work is registered from a module's `setup(app)` in `SETUP_MODULES`.
- `web.py` handles routing and JSON (`@router.route("POST", "/trips/{id}/signup", auth=MEMBER)`).
- `errors.py` defines refusals: `raise ApiError(TRIP_FULL, "That trip is full.")`.
- `validate.py` checks request fields.
- `store.py` holds all data: `with app.store.transaction() as state:` locks, then saves durably.
- `clock.py` gives `app.clock.now()` (honours `now.txt`) and `app.clock.show(t)` for club time.
- `runner.py` runs timed jobs: `runner.schedule(state, kind, run_at, payload, key=...)`.
- `mail.py` sends mail: `app.mailer.queue(state, kind, to, values, reply_to=[...])` inside the
  action's transaction. Mail is delivered before the reply, and failures are retried.
- `auth.py` handles sessions, login links and the link throttle, and works out who is calling.
- `members.py` holds member rules (last-organiser guard, switch-off, erase). Other features react
  to a switch-off or demotion through `app.member_hooks` (see its docstring).
- `trips.py` holds the trip record (with its `going` and `waiting` bookings) and how a trip is shown.
  `api_trips.py` holds the endpoints. Other features react to a new time, a change in places or a
  cancellation through `app.trip_hooks` (see `trips.py`).
- `bookings.py` holds the booking engine (sign-up, drop-out, accept, guests, `settle()` which hands
  out free places after every change); `api_bookings.py` holds its endpoints. Features that care when
  someone gets a place add `fn(state, trip, member_id, now)` to `app.booking_hooks.placed`.
- `reminders.py` sends reminders (one timed job per trip, plus the `placed`, time-change and
  cancel hooks); `app.startup` replans them every start.
- `transfer.py` holds the export file's shape and the import checks; `api_transfer.py` is
  `GET /export`.
- `actionlog.py` records the organisers' log: `actionlog.record(state, now, actionlog.SIGNUP, by=..., member=..., trip=...)`.

Tests: `python3 -m unittest discover -s tests -t .`
