# Club trips service

The back end for the walking club's trips: sign-ups, waiting lists, logins and email.
Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

`ORGANISER_EMAIL` is needed on the very first start only.

## Running it

- **Data** is all under `DATA_DIR`: `club.db`, `config.json`, `outbox/`, `error.log`.
  The service makes **no backups**: copy the folder. Restoring an old copy loses
  recent sign-ups and may send some emails twice.
- **Problems** are written to `DATA_DIR/error.log`. Nothing alerts anyone if the
  service stops.
- **Email** that never gets through is listed at `GET /mail/failures`. Organisers
  have to look; they are not emailed about it.
- **Wording** of emails is in `templates/`, one file per kind of email. The first
  line is the subject. Words starting with `$` are filled in by the service.
- **Mail service:** to change it, add a sender to `club/mail.py` and set
  `MAIL_SENDER` (environment, or `mail_sender` in `config.json`).

## Settings (`DATA_DIR/config.json`, restart after changing)

| Setting | Normal value | Meaning |
|---|---|---|
| `claim_hours` | 24 | How long an offered place is held |
| `late_window_hours` | 24 | Before a trip, free places go to whoever accepts first |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `timezone` | Europe/London | The club's time zone |
| `club_contact` | "" | Where replies go if a trip has no contacts ("" = first organiser) |
| `login_link_days`, `login_links_per_hour` | 7, 3 | Login links |
| `session_days` | 90 | How long a login lasts |
| `mail_retry_hours` | 24 | How long a failed email is retried |

## The API

The calls in `CONTRACT.md`, and these for the screens to use:

| Call | Who | Does |
|---|---|---|
| `POST /trips/{id}/signup` with `guest_name` | member | brings a guest, adds one, or corrects the name |
| `POST /trips/{id}/dropout` with `{"guest_only": true}` | member | removes the guest only |
| `POST /trips/{id}/accept` | member | takes an offered or open place |
| `member_id` in any of the three above | organiser | does it for that member |
| `contacts` (member ids) on `POST`/`PATCH /trips` | organiser | who gets the trip's replies and alerts |
| `GET /trips?past=true` | member | includes past trips |
| `GET /members` | organiser | everyone, including removed members |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser`, `hidden` |
| `POST /members/{id}/erase` | organiser | wipes a removed member's details |
| `GET /log` | organiser | who did what, and when |
| `GET /mail/failures` | organiser | emails given up on |
| `POST /logout`, `POST /logout/all` | member | signs out here, or everywhere |

## Where things are

| File | Holds |
|---|---|
| `club/places.py` | **The queue rules**: offers, promotions, late places, reminders |
| `club/bookings.py`, `trips.py`, `members.py`, `auth.py` | What each call does |
| `club/api.py` | Routes and permissions |
| `club/app.py` | Wiring and the timer |
| `club/mail.py` | Sending and retrying |

Each example in `CASES.md` is a test in `tests/test_cases.py`. Where the machine
forbids listening on a port, the tests run the same app and HTTP handler
in-process over a socket pair.

## Choices worth checking with the committee

- If someone holds an offer of one place and a second frees, they and their guest
  both move up, **even if a pair ahead of them let an earlier offer run out**.
- "Sign out everywhere" also stops any login links already emailed.
- If the first organiser is no longer a member, replies fall back to another organiser.
