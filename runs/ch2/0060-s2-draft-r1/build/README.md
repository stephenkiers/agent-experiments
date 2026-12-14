# Club trips

The back end for a walking club's trips: sign-ups, waiting lists, login by
emailed link, and the emails that go with them. Python 3.9 or later, standard
library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used on the very first start, to create the first
organiser (named "Organiser"). Back up `DATA_DIR`; it holds everything. Run one
server per `DATA_DIR`.

Tests: `python3 -m unittest`

## Settings: `DATA_DIR/config.json`

Optional, and read when the service starts (restart after editing).

| Setting | Default | Meaning |
|---|---|---|
| `club_name` | `"Walking Club"` | Used in email subjects and sign-offs |
| `club_contact` | none | Gets trip mail when a trip has no contacts left |
| `timezone` | `"Europe/London"` | Times in emails, and the reminder hour |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `late_window_hours` | 24 | Inside this, nobody is moved up automatically |
| `empty_place_alert_hours` | 6 | When contacts hear about empty places (0 turns it off) |
| `guest_limit` | 1 | Guests per member (0 for none) |
| `claim_hours` | none | **Does nothing yet.** No rule has been agreed for it |
| `mail_sender` | `"club.outbox"` | See below; `MAIL_SENDER` in the environment wins |

## Mail

Nothing is really emailed yet: each message is a file in `DATA_DIR/outbox/`.
To use a mail service, write a module with `send(message)`, where `message` is
a dict with `to`, `subject`, `body` and `kind`, make it importable (the
repository root or `PYTHONPATH`), and set `MAIL_SENDER` to its name.

`send` should raise if it fails: the message is kept and retried, with longer
gaps each time. It should also use a timeout, because messages are sent one at
a time and a call that hangs holds up the rest.

## API

JSON in and out. Errors are `{"error": "..."}` with a 4xx status. All calls but
`/health` and the two login calls need `Authorization: Bearer <session>`.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` (from the link); returns `session` |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` | member | add `?past=true` to include trips that have started |
| `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `guest_name` |
| `POST /trips/{id}/accept` | member | |
| `POST /trips/{id}/dropout` | member | |

Organisers can add `member_id` to the last three to act for someone who phoned.

For whoever builds the screens:

- Signup, accept and dropout reply with `status`: `going`, `waiting` (with
  `position`) or `not_going`.
- Signing up again changes the guest: a new `guest_name` renames or adds, `""`
  removes, and leaving it out changes nothing. If `guest_limit` is above 1,
  send the whole list as `guest_names`.
- Each trip also has `cancelled`, and `you`: the caller's own status and guests.
- A `going` list shown to a member with a place has only `name` ("Mary O."),
  includes the caller, and lists guests as separate entries. Organisers get
  full names and phones, with `guest_name` / `guest_names` on the booking, plus
  `waiting` and `contacts`.
- The login link points at `https://club.example/login?token=...`; a screen
  there should pass the token to `POST /login`.

## The rules, briefly

- A member and guest are one booking: they get places, or wait, together.
- More than 24 hours ahead, free places go to the queue in order, skipping a
  booking too big to fit (it keeps its position).
- In the last 24 hours everyone waiting is emailed and the first to accept gets
  the place. Newcomers cannot jump ahead of someone waiting who would fit.
- Nobody is ever removed because an organiser cut the number of places.
- Once a trip starts, nothing about it can change.
- Removing a member switches them off. Past trips still show them.

## Code

`club/bookings.py` holds the places and queue rules; start there. `timed.py` is
reminders and alerts, `messages.py` all the wording, `trips.py` and
`members.py` the rest of the domain, `api.py` the routes, `http.py` and
`main.py` the plumbing, `mail.py` delivery.
