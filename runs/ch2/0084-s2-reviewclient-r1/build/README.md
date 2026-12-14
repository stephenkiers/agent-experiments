# Walking club trip sign-ups

The back end for trip sign-ups, waiting lists and reminders. Python 3.9+, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
```

It listens on 127.0.0.1 only. To put it on the internet, run it behind a web server that
provides HTTPS. Run one copy per data folder.

## Looking after it

- **Data** is all in `DATA_DIR`. To back it up, stop the server and copy the folder. After
  restoring an old copy, recent sign-ups are missing and some emails may be sent again.
- **Is it up?** `GET /health` answers 503 if timed work or mail delivery keeps failing.
  Errors are written to standard error. Every error reply carries a `request_id`, which also
  appears in the log and against any mail that request queued.
- **Mail that did not go** is listed at `GET /mail/failures`. It is retried for
  `mail_retry_hours`, then kept for a year and left alone. Check this list now and then.
  Sent mail is dropped from the database after 30 days; history is never deleted.
- **Real email.** By default each email is a JSON file in `DATA_DIR/outbox/`. To use a mail
  service, write a sender class that raises `MailSendError` (see `club/mail.py`) and set `MAIL_SENDER=module:ClassName`.
- **Wording** is in `templates/`, one file per kind of email. The first line is the subject.
  Words starting with `$` are filled in; keep them spelt as they are. Write `$$` for a dollar
  sign. Changes apply to the next email, with no restart.

## Settings: `DATA_DIR/config.json`

Created on first start. Changes apply without a restart. A setting left out takes its default.

A broken file is never half-used. Bad JSON, an unknown setting or a bad value stops the server
from starting, with one line saying what is wrong. If the file breaks while the server is
running, requests get 503 and nothing is sent until it is put right. Edit a copy and move it
into place to avoid that.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Used for every time shown or emailed |
| `club_contact` | first organiser | Reply address if a trip has no contacts |
| `late_window_hours` | 24 | Freed places must be accepted this close to a trip |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `max_guests` | 1 | Guests per member per trip |
| `login_link_days` | 7 | How long a login link works |
| `login_links_per_hour` | 3 | Per email address |
| `session_days` | 90 | How long a login lasts |
| `mail_retry_hours` | 48 | How long to keep retrying failed mail |
| `login_url` | `https://club.example/login` | The page the emailed link opens |

## How places work

- First come, first served. A freed place goes to the first person waiting, who is emailed.
- A member and guest are one booking and are never split. If there is room for only one, a
  waiting pair is passed over but keeps its turn.
- In the late window nothing is handed out. Those waiting who would fit are emailed and the
  first to accept gets it. A new sign-up joins the list while someone waiting could use a place.
- Cutting a trip's places below the number going removes nobody.
- Sign-ups and drop-outs close when the trip starts. Members can drop out up to then.

## API

Request and reply bodies are JSON. Refusals are 4xx with `{"error": "..."}`. All calls except
the first three need `Authorization: Bearer <session>`. **O** means organisers only.

| Call | Notes |
|---|---|
| `GET /health` | |
| `POST /login/request` `{email}` | Same reply whether or not the address is a member |
| `POST /login` `{token}` | Returns `session`, `member_id`, `organiser` |
| `POST /logout` `{everywhere?}` | |
| `GET /me` | |
| `GET /members` (O) | Includes removed members, with `active: false` |
| `POST /members` (O) `{email, name, phone?, organiser?}` | Re-adding a removed address restores that record |
| `PATCH /members/{id}` | O: `name`, `phone`, `email`, `organiser`. Members: own `name`, `phone` |
| `DELETE /members/{id}` (O) | Switches off; history is kept |
| `GET /trips` | Upcoming only; `?past=true` for all |
| `GET /trips/{id}` | What is shown depends on who asks |
| `POST /trips` (O) `{title, starts_at, places, description?}` | |
| `PATCH /trips/{id}` (O) | Any of the above, and `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` (O) `{reason?}` | Cannot be undone |
| `POST /trips/{id}/signup` `{guest_name?}` | Call again with `guest_name` to add a guest |
| `POST /trips/{id}/accept` | Take a free place from the waiting list |
| `POST /trips/{id}/dropout` `{guest_only?}` | |
| `GET /log` (O) | Who did what, when. Filter with `?trip_id=` or `?member_id=` |
| `GET /mail/failures` (O) | |

For `signup`, `accept` and `dropout` an organiser can pass `member_id` to act for someone. An
organiser can also pass `over_limit: true` to `signup` to give a place on a full trip.

Lists (`/trips`, `/members`, `/log`, `/mail/failures`) come a page at a time: `?limit=` and
`?offset=`, with `more: true` if there is more. `/log` pages back from the newest entry.

A trip also has `description`, `starts_at_local`, `cancelled`, and `my_booking` if you are on it.

## Code and checks

| File in `club/` | What is in it |
|---|---|
| `rules.py` | The rules about places, as pure functions |
| `bookings.py`, `trips.py`, `members.py`, `auth.py`, `history.py` | What each call does |
| `notices.py`, `mail.py` | Emails about trips; queuing and sending |
| `store.py`, `db.py` | All the SQL, and the schema |
| `routes.py`, `web.py`, `worker.py` | The API, the HTTP server, the background thread |
| `validate.py`, `config.py`, `limits.py` | Input checks, settings, fixed bounds |

```sh
./check.sh
```

runs the lint, the strict type check and all the tests. The first run installs `ruff` and
`mypy` into `.venv`. Some tests start a real server on a local port.
