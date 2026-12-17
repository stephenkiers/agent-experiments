# Walking club trips

The back end for trip sign-ups: members log in with an emailed link, sign up for trips, drop out
and wait for places. Organisers set trips up and see who is coming. Mail is written to
`DATA_DIR/outbox/` as one JSON file per email, with `to`, `subject`, `body`, `kind` and `sent_at`.

It uses only the Python 3 standard library (3.9 or later).

```sh
PORT=8080 DATA_DIR=./data ORGANISER_EMAIL=organiser@example.org python3 server.py
python3 -m unittest discover -s tests      # run the tests
```

## Layout

| File | What it holds |
|---|---|
| `server.py` | Start-up: reads the environment, starts the HTTP server and the scheduler (ticks every 0.5 s). |
| `clubtrips/club.py` | **All the club's rules.** Start here. |
| `clubtrips/messages.py` | The wording of every email. |
| `clubtrips/http_api.py` | URL routing, login checks, JSON in and out. |
| `clubtrips/storage.py` | `DATA_DIR/state.json` (all data, replaced atomically) and the outbox. |
| `clubtrips/config.py` | Settings and their defaults. |
| `clubtrips/timeutil.py` | Time parsing and formatting, and the clock (`DATA_DIR/now.txt` overrides it). |
| `tests/test_service.py` | End-to-end tests through the HTTP handler. |

## Settings

Defaults are in `clubtrips/config.py`. `config.json` in this folder overrides them, and
`DATA_DIR/config.json`, if present, overrides that. Restart to apply changes.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used for reminder times and in every email (24-hour HH:MM). |
| `late_window_hours` | 24 | In this last stretch before a trip nobody is moved up automatically; see below. |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminders go this many days before, at this hour club time. |
| `empty_place_alert_hours` | 6 | If a place is still empty this long before the start, the trip's contacts are emailed (once). |
| `club_contact` | `ORGANISER_EMAIL` | Gets trip mail when a trip has no organiser contacts left. |
| `login_link_days` | 7 | How long a login link works. It can be used more than once. |
| `session_days` | 90 | How long a login lasts. |
| `login_url`, `club_name` | | Used in the login email. |

## API

All bodies are JSON. Errors are a 4xx status with `{"error": "plain message"}`. Every call except
`/health`, `/login/request` and `/login` needs `Authorization: Bearer <session>`.
Times are ISO 8601 UTC, e.g. `2027-05-01T08:00:00Z`.

### Logging in

| Call | Body | Reply |
|---|---|---|
| `POST /login/request` | `{"email"}` | 200 `{}` always. If the address belongs to a current member, a login email is sent. |
| `POST /login` | `{"token"}` | 200 `{"session", "member_id", "organiser"}`; 401 if the link is unknown or expired. |
| `POST /logout` | | 200; ends this session. |
| `GET /me` | | 200, your own member record. |

### Members (organisers only)

| Call | Body | Reply |
|---|---|---|
| `POST /members` | `{"email", "name", "phone", "organiser"}` | 201 `{"id"}`. 409 if the email is already a current member. Adding a removed member's email switches them back on with the same id. |
| `POST /members/import` | `{"members": [ {…}, … ]}` | 200 `{"created": [ids], "errors": [{"index", "error"}]}`. Good rows are added even if others fail. |
| `GET /members` | `?include_removed=true` optional | 200 `{"members": [...]}` |
| `GET /members/{id}` | | 200, the member. |
| `PATCH /members/{id}` | any of `email`, `name`, `phone`, `organiser` | 200, the member. |
| `DELETE /members/{id}` | | 200. Switches the member off (see below). |

The club always keeps at least one organiser: removing or demoting the last one is refused (409).

### Trips

| Call | Who | Body | Reply |
|---|---|---|---|
| `POST /trips` | organiser | `{"title", "starts_at", "places"}`, optional `description`, `meeting_point`, `contacts` | 201 `{"id"}` |
| `PATCH /trips/{id}` | organiser | any of the above | 200, the trip |
| `POST /trips/{id}/cancel` | organiser | | 200 |
| `GET /trips` | anyone | `?past=true` to include trips that have started | 200 `{"trips": [...]}`, by start time |
| `GET /trips/{id}` | anyone | | 200, the trip |
| `POST /trips/{id}/signup` | member | `{}`, optional `guest_name`; organisers may add `member_id` | 200 `{"status": "going"}` or `{"status": "waiting", "position": n}` (plus `guest_name`) |
| `POST /trips/{id}/dropout` | member | `{}`, optional `guest_only: true`; organisers may add `member_id` | 200 |
| `POST /trips/{id}/accept` | member | `{}`; organisers may add `member_id` | 200 `{"status": "going"}`; 409 if no place fits any more |

Every trip has `id`, `title`, `starts_at`, `places`, `places_taken`, `waiting_count`, `cancelled`,
`description`, `meeting_point` and `my_booking` (your own `status`, `guest_name` and `position`, or
`null`). `GET /trips/{id}` adds:

- for organisers: `going` and `waiting` (in order), each `{"member_id", "name", "phone", "guest_name"}`,
  and `contacts`;
- for a member who has a place: `going`, each `{"member_id", "name": "Mary O.", "guest_name": "John S."}`;
- for anyone else: nothing more — just the count in `places_taken`.

`places` must be at least 1. `starts_at` must be in the future. Trips that are cancelled or have
started can't be changed, signed up to or dropped out of (409).

## How the rules work

**Places.** `places_taken` counts members and guests with a place. A member and their guest are
one booking: they hold places together and wait together. Only one guest per member per trip.

**Waiting list.** A full trip puts new sign-ups at the back of the waiting list. Dropping out and
signing up again also goes to the back. When places free up (a drop-out, more places, a member
removed) the waiting list is worked through in order and each person moved up is emailed. A
member with a guest who needs two places when only one is free keeps their place at the front,
and the place goes to the next person who needs only one.

**The last 24 hours** (`late_window_hours`). Nobody is moved up automatically. When a place frees
up, everyone waiting who would fit is emailed (`place_offer`) and the first to call `accept` gets
it. Someone signing up afresh while a place is free also gets it at once — first come, first
served, as for the people waiting.

**Fewer places than people going.** Nobody is removed; the trip just takes no more sign-ups until
there is room again. More places move people up by the normal rules.

**Guests.** Add one with a second `signup` carrying `guest_name`. If the member has a place and the
trip is full, that is refused and their own place is unchanged. Signing up again with a different
`guest_name` renames the guest; `dropout` with `guest_only: true` removes the guest only (which
frees a place).

**Reminders** go to people with a place at `reminder_hour` club time, `reminder_days` before the
trip's day. Anyone who gets a place after that time is reminded straight away, once. If the start
time changes and the new reminder time is still ahead, everyone is reminded again then.

**Empty places.** `empty_place_alert_hours` before the start, if any place is empty, the trip's
contacts are emailed once — even if people are waiting, since an offer can go unanswered. Contacts
start as the organiser who made the trip and are set with `contacts` (organiser ids) on
`PATCH /trips/{id}`. If none are left, the mail goes to `club_contact`.

**Removing a member** logs them out and stops their login links. Their bookings on trips that
haven't started are removed and the places passed on in the usual way. Their records on past
trips stay, with name and phone, for the club's history.

**Emails** (`kind`): `login`, `reminder`, `signed_up`, `waiting_list`, `dropped_out`,
`booking_changed` (guest added/renamed/removed), `moved_up`, `place_offer`, `place_confirmed`
(after `accept`), `trip_changed` (title, start time or meeting point; sent to everyone going or
waiting), `trip_cancelled` (everyone going or waiting), `empty_place_alert`. Members get a
confirmation for their own sign-ups and drop-outs; when an organiser acts for them, the email says so.

**Other choices.** Organisers can sign up for trips like anyone else. There is no limit on how many
trips a member can be on, and overlapping trips are allowed. Organisers acting for a member follow
the same rules as the member (to get round a full trip, raise `places`).
