# Walking club trip bookings

The back end for trip sign-ups: members, trips, waiting lists and email.
Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=secretary@example.org python3 server.py
```

Before committing changes:

```sh
pip install -r requirements-dev.txt     # once: ruff and mypy
make check                              # lint, strict type check, all tests
```

`ORGANISER_EMAIL` becomes the first organiser. The server listens on 127.0.0.1
only, so put a web server with HTTPS in front of it.

## Settings

`DATA_DIR/config.json` is created on first start. Changes apply without a restart.
A setting you leave out has its default. Anything wrong in the file (a stray comma,
a misspelled name, a bad value) stops the server starting, with one line saying
what. If it breaks while the server is running, requests get a 503 and the log
says why, until it is fixed.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time: what organisers type, reminders and every time in mail |
| `club_contact` | first organiser | Replies for a trip with no contacts |
| `site_url` | `https://club.example` | Start of links in emails |
| `late_window_hours` | 24 | Before a trip, freed places must be accepted |
| `empty_place_alert_hours` | 6 | If a place is still empty this long before the start, the trip's contacts are emailed. 0 turns it off |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes (club time) |
| `guests_per_member` | 1 | 1, or 0 to stop new guests |
| `login_link_days` | 7 | How long a login link works |
| `login_links_per_hour` | 3 | Per address |
| `session_days` | 90 | How long someone stays logged in |
| `mail_retry_hours` | 48 | How long failed mail is retried (never past the trip's start) |

## Email wording

Each kind of email is a text file in `templates/`. The first line is the subject.
Words starting with `$` are filled in; keep the ones you want. Write `$$` for a
dollar sign. Changes apply to the next email. Save files as UTF-8. The server
won't start if one is missing or unreadable; if that happens while it runs, the
affected emails wait and show under `/mail/failures`.

## Mail service

`MAIL_SENDER` (environment) chooses how mail leaves. The only one so far is
`outbox`, which writes files to `DATA_DIR/outbox/`. See the top of
`club/mail.py` to add a real service; it must also pass on `reply_to`.

## API

The calls in `CONTRACT.md`, plus:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` books a guest. Organisers: `member_id` to act for someone, `over_limit: true` to give a place on a full trip |
| `POST /trips/{id}/dropout` | member | `guest_only: true` removes just the guest. Organisers: `member_id` |
| `POST /trips/{id}/accept` | member | Take a short-notice free place. Organisers: `member_id` |
| `POST`, `PATCH /trips` | organiser | Also accept `description` and `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | Optional `reason` |
| `GET /trips?past=true` | member | Include past trips |
| `GET /members` | organiser | Current members |
| `PATCH /members/{id}` | organiser, or self | Self: `name` and `phone` only |
| `POST /logout` | member | `everywhere: true` for a lost phone (also cancels login links) |
| `GET /log` | organiser | Who did what and when; `?trip_id=`, `?member_id=` |
| `GET /mail/failures` | organiser | Mail that has failed, whether still retrying or given up |

Times sent without `Z` or an offset (`2027-06-12T09:00`) are club time. Replies give
`starts_at` in UTC and `starts_at_local` in club time.

Lists come in pages: `/trips`, `/members` and `/mail/failures` take `limit` and
`offset` and return `next_offset`. `/log` returns the newest entries; pass
`next_before` back as `before` for older ones. Error replies carry a `request_id`
that also appears on the matching log lines.

## Rules worth knowing

The client's decisions are in `ANSWERS.md`. Where they left it open:

- Members can drop out, and sign up, until the trip starts.
- If people are waiting and could use a free place, a newcomer joins the list
  behind them rather than taking it.
- Organisers on a trip are emailed when a place frees up at short notice.
- A new time or title is emailed to everyone going or waiting; a new time also
  brings a new reminder. Other changes are not emailed.
- A started trip's time and places are fixed. A cancelled trip can't be reopened.
- Adding the email address of a removed member brings their old record back.
- A newer login link does not cancel older ones.
- Members are not emailed to confirm what they did themselves.

## How the code is laid out

| File in `club/` | Job |
|---|---|
| `web.py` | HTTP, routing and the timer |
| `requests.py`, `validate.py`, `settings.py`, `config.py` | Checking what comes in |
| `bookings.py`, `trips.py`, `members.py`, `auth.py`, `reminders.py`, `alerts.py` | The rules |
| `views.py`, `notify.py` | What people are shown and told |
| `mail.py` | Queueing and sending |
| `store.py`, `db.py` | All the SQL |
| `models.py`, `limits.py`, `errors.py` | Records, fixed numbers, errors |

## Looking after it

Everything is in `DATA_DIR`. To back it up, stop the server and copy the folder
(or use `sqlite3 data/club.db ".backup copy.db"` while it runs). Restoring an old
copy loses later changes and may send some emails again. The newest 100,000 log
entries and 1,000 given-up emails are kept. Errors go to standard
error; `GET /health` shows the server is up.

Not built: bulk import of members, erasing a person's details on request,
payments, attendance records, emergency contacts, and restrictions on who may
join a trip.
