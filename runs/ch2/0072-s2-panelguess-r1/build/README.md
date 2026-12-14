# Walking club trip sign-up (back end)

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

Python 3.9 or later, standard library only. It listens on 127.0.0.1, so put a web server with
HTTPS in front of it before anyone outside the machine uses it. Tests:

    python3 -m unittest discover -s tests

**Until a mail service is chosen, no email reaches anybody.** Messages are written as files in
`DATA_DIR/outbox/`.

## Looking after it

- **Settings** are in `DATA_DIR/config.json`, created on first start. Restart after editing. A
  setting that makes no sense stops the service from starting and says which one.
  **Fill in `club_contact`**: replies go there when a trip has no contacts left.

  | Setting | Default | Meaning |
  |---|---|---|
  | `club_name` | Walking Club | used in emails |
  | `club_contact` | empty | fallback reply address |
  | `timezone` | Europe/London | for everything people read |
  | `site_url` | https://club.example | where links in emails point |
  | `late_window_hours` | 24 | freed places are offered, not given, this close to a trip |
  | `reminder_days`, `reminder_hour` | 2, 9 | when the reminder goes |
  | `guests_per_member` | 1 | 0 or 1 |
  | `login_link_days` | 7 | how long a login link works |
  | `login_links_per_hour` | 3 | per address |
  | `session_days` | 90 | how long a login lasts |
  | `mail_retry_hours` | 24 | how long a failed email is retried |
  | `mail_sender` | file | see below; the `MAIL_SENDER` environment variable overrides it |

- **Email wording** is in `templates/`, one file per kind of email: a `Subject:` line, a blank
  line, the message. Words in `{braces}` are filled in; use only the ones already in that file. If an
  edit breaks a file, the standard wording is sent and the error log says why. Changes apply to
  the next email, without a restart.
- **Problems** are written to `DATA_DIR/error.log` and the terminal. Nothing alerts anyone if the
  service stops.
- **Backups:** none are made. Copy `DATA_DIR` regularly, with the service stopped or using
  `sqlite3 club.db ".backup copy.db"`. After restoring an old copy, later sign-ups are lost and
  some emails may be sent twice.
- **A new mail service:** write a class with `__init__(self, data_dir)` and `send(uid, message)`
  that raises on failure, and set `MAIL_SENDER=module:ClassName`. `message` has `to`, `subject`,
  `body`, `kind` and `reply_to` (a list).
- **Erasing someone's details** has to be done by hand in `club.db` (`members` table). The log may
  also mention them and is deliberately protected against change.

## API

JSON in and out. Refusals are 4xx with `{"error": "..."}`. Times sent in are ISO 8601 with a zone;
`*_local` fields are club time. All calls but the first three need `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | same reply for members and strangers |
| `POST /login` `{token}` | anyone | gives `session`, `member_id`, `organiser` |
| `POST /logout`, `POST /logout/everywhere` | member | "everywhere" also cancels login links |
| `GET /members` (`?removed=true`) | organiser | `{members: [...]}` |
| `POST /members` `{email, name, phone, organiser}` | organiser | a removed address is switched back on |
| `PATCH /members/{id}` | organiser | any of the four fields |
| `DELETE /members/{id}` | organiser | switches the member off |
| `GET /trips` (`?past=true`) | member | upcoming, soonest first |
| `GET /trips/{id}` | member | what is shown depends on who asks |
| `POST /trips` `{title, starts_at, places}` | organiser | optional `description`, `contacts` (organiser ids) |
| `PATCH /trips/{id}` | organiser | same fields |
| `POST /trips/{id}/cancel` | organiser | optional `reason` |
| `POST /trips/{id}/signup` | member | optional `guest_name` (`""` removes the guest) |
| `POST /trips/{id}/dropout`, `/accept` | member | |
| `GET /log` | organiser | `{entries: [...]}` |
| `GET /mail/failures` | organiser | `{failures: [...]}` |

Organisers add `member_id` to `signup`, `dropout` or `accept` to act for someone else.

Every trip has `you`: your `status` (`going`, `waiting`, `not_signed_up`), `position`,
`guest_name` and `can_accept`, so a screen knows which buttons to show.

## The rules

- First come, first served. A member and guest get places, or wait, together.
- A freed place goes to the first person waiting who fits. A pair that does not fit is passed
  over and keeps its turn.
- In the last 24 hours nobody is moved up. Everyone waiting is emailed and the first to accept
  gets the place; a pair offered one place may take it without the guest. While people are
  waiting, newcomers join the queue. The trip's contacts are told of changes so they can phone.
- Cutting the number of places removes nobody.
- Nothing changes once a trip has started; cancelled trips cannot be reopened.
- One reminder per person per trip date (a moved trip gets a new one).

## Layout

`club/bookings.py` holds the rules above; `trips.py`, `members.py` and `auth.py` what their names
say; `mail.py` and `wording.py` email; `api.py` the HTTP routes; `db.py` the tables.
