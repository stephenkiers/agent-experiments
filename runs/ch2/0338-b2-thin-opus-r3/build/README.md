# Walking club trips — back end

A small JSON-over-HTTP service. Members sign up for trips, drop out, and wait for places when a
trip is full. Organisers set trips up and see who is coming. It uses only the Python 3 standard
library (3.9 or newer).

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=chair@example.org python3 server.py
python3 -m unittest discover -s tests -v     # end-to-end tests
```

- `PORT`: the port to listen on (127.0.0.1).
- `DATA_DIR`: where everything is kept. `club.db` (SQLite), `outbox/` (one JSON file per email),
  and an optional `now.txt` and `config.json`.
- `ORGANISER_EMAIL`: the first organiser. Created on first start if that address is unknown.
- `DATA_DIR/now.txt`: if present, its ISO 8601 UTC time is used as "now". It is read afresh each
  time. Tests use it to move the clock.

## Layout

| File | What it does |
|---|---|
| `server.py` | Start-up and the background thread that does timed work every half second |
| `club/service.py` | All the club's rules (places, waiting list, reminders, …) |
| `club/messages.py` | The wording of every email |
| `club/api.py` | HTTP routes |
| `club/store.py` | Database schema |
| `club/config.py` | Settings and their defaults |
| `club/clock.py`, `club/outbox.py` | The clock, and writing emails to the outbox |

## Settings

Defaults are in `club/config.py`. `config.json` (next to `server.py`) overrides them, and
`DATA_DIR/config.json` overrides that. Restart after changing them.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time. Used for email times (24-hour HH:MM) and the reminder hour |
| `late_window_hours` | 24 | In this last stretch before a trip nobody is moved up automatically (see below) |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder at 09:00 club time two days before the trip's date |
| `empty_place_alert_hours` | 6 | Contacts are emailed if a place is still empty this close to the start |
| `club_contact` | `ORGANISER_EMAIL` | Gets trip alerts when a trip has no contacts left |
| `login_link_days` | 7 | A login link works this long, and can be used more than once |
| `session_days` | 90 | How long a login lasts |
| `login_url` | `https://club.example/login` | Base of the link in login emails |
| `club_name` | `The Walking Club` | Signs the emails |

## API

Bodies are JSON. A refused call gets a 4xx status and `{"error": "<plain message>"}`. Every call
except `/health`, `/login/request` and `/login` needs `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | 200 `{"ok": true}` |
| `POST /login/request` `{"email"}` | anyone | Always 200, so the call can't be used to check who is a member. Members get a `login` email |
| `POST /login` `{"token"}` | anyone | `{"session", "member_id", "organiser", "name"}` |
| `POST /logout` | logged in | Ends this session |
| `GET /me` | logged in | Your own record |
| `GET /members[?include_removed=true]` | organiser | |
| `POST /members` `{"email", "name", "phone", "organiser"}` | organiser | 201 `{"id"}`. A removed member's address switches the old record back on (same id, history kept). 409 if the address is in use |
| `POST /members/import` `{"members": [ ... ]}` | organiser | Adds many members at once. Good rows are added and bad ones are listed in `errors` |
| `GET /members/{id}` | organiser (or yourself) | |
| `PATCH /members/{id}` | organiser | Any of `name`, `phone`, `email`, `organiser` |
| `DELETE /members/{id}` | organiser | Switches the member off. See below |
| `POST /trips` | organiser | `title`, `starts_at`, `places`, plus optional `description`, `meeting_point`, `contacts` |
| `PATCH /trips/{id}` | organiser | Any of the fields above. `contacts` is a list of organiser ids |
| `POST /trips/{id}/cancel` | organiser | |
| `GET /trips[?include_past=true]` | logged in | Upcoming trips (cancelled ones included, marked), soonest first |
| `GET /trips/{id}` | logged in | |
| `POST /trips/{id}/signup` | logged in | `{}` or `{"guest_name"}`. Organisers may add `member_id` |
| `POST /trips/{id}/dropout` | logged in | Organisers may add `member_id` |
| `POST /trips/{id}/accept` | logged in | Takes a place that was offered in the late window. Organisers may add `member_id` |

A trip has `id`, `title`, `description`, `meeting_point`, `starts_at`, `places`, `places_taken`,
`places_free`, `waiting_count`, `cancelled` and `started`. It also has the caller's own
`my_status` (`going`, `waiting` or `null`), `my_guest_name`, and `my_position` when waiting.
`GET /trips/{id}` adds:

- **organisers**: `going` and `waiting` (in order), each `{member_id, name, phone, guest_name}`,
  plus `contacts`;
- **a member with a place**: `going`, each `{name, guest_name}` shortened to "Mary O.";
- **anyone else**: no list, only the counts. Phone numbers are only ever shown to organisers.

Sign-up replies are `{"status": "going"}` or `{"status": "waiting", "position": n}`, each with
`guest_name`.

## Rules

From the club's answers:

- **Moving up.** When a place frees up, waiting bookings move up automatically in order, and each
  one is emailed (`place_given`). A booking that doesn't fit (a member with a guest when only one
  place is free) keeps its place at the front of the queue, and the place goes to the next booking
  that fits.
- **Last 24 hours** (`late_window_hours`). Nobody is moved up automatically. Everyone waiting whose
  booking fits gets a `place_offer` email, and the first to call `accept` gets the place.
- **Guests.** One named guest per booking. The guest takes a place, and the member and guest have a
  place or wait as a pair. To add a guest later, sign up again with `guest_name`. If the trip is
  full this is refused, and the booking stays as it was.
- **Dropping out** is allowed until the trip starts. Signing up again puts you at the back of the
  queue. Sign-ups close when the trip starts.
- **Fewer places** never removes anyone. The trip stays over-full and takes no new places until it
  is back under its limit. **More places** move people up by the normal rules.
- **Cancelling** emails everyone going or waiting. The trip stays in the list with `cancelled: true`.
- **Reminders** (`reminder`) go only to people with a place, at `reminder_hour` club time,
  `reminder_days` before. Someone who gets a place after that time gets one at once, and only once.
- **Empty places.** If a place is empty `empty_place_alert_hours` before the start, the trip's
  contacts are emailed (`empty_place`), even if people are waiting. This happens once per trip.
  Contacts start as the organiser who made the trip. If none are left, the email goes to
  `club_contact`.
- **Removing a member** switches them off. They are logged out and can't log in, and their places
  on future trips are passed on in the usual way. Past trips still show them.
- **Login links** last 7 days and can be reused. Sessions last 90 days.

Where the club left the choice to us:

- **Start time or meeting point changed:** everyone going or waiting is emailed (`trip_changed`).
  A changed start time also resets reminders, so people going get one for the new time, at once if
  that time has already passed. The empty-place check starts again too. Title, description and
  number of places don't trigger emails on their own; anyone moved up is emailed as usual.
- **Emails for your own actions:** none. The app shows the result straight away. When an
  organiser acts for a member (signs them up, drops them out, changes their guest, accepts for
  them), the member is emailed.
- **Organiser signs up a member on a full trip:** the member joins the waiting list like anyone
  else. To squeeze someone in, raise `places`.
- **A new sign-up in the last 24 hours** takes a free place straight away if it fits. People
  already waiting were offered the place and haven't taken it, and an empty seat is the worst
  outcome.
- **Changing or removing a guest:** sign up again with a new `guest_name`, or with `null`/`""` to
  remove the guest. Removing a guest frees a place, which is passed on as usual.
- **Members in fellow walkers' lists:** guests appear with the member who brought them,
  shortened the same way. No phone number is kept for guests; the member's number covers them.
- **No limits** on overlapping trips or on how many trips one member is on.
- **Organisers** can sign up for trips like any member.
- **Removed members can be added again** with the same address. Their old record and history come
  back.
- **The last organiser** can't be removed or demoted, so the club can't lock itself out.
- **Bulk import** of the existing members is available through `POST /members/import`.
- **Extra trip details:** optional `description` and `meeting_point`.
- **Trips** must start in the future and have at least one place. Started or cancelled trips can't
  be changed.

Email kinds: `login`, `reminder`, `place_given`, `place_offer`, `cancelled`, `trip_changed`,
`signup`, `dropout`, `booking_changed`, `empty_place`.
