# Walking club trip sign-ups

The back end only: JSON over HTTP. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. For members to reach it, put it behind a web
server that provides HTTPS. `GET /health` answers 200 when it is up.

## Settings

`DATA_DIR/config.json` holds the numbers the committee may change. All are
optional, and changes apply without a restart (except `mail_sender`). A bad
value is reported on the console and the default used.

| Key | Default | Meaning |
|---|---|---|
| `club_name` | `Walking Club` | Used in emails |
| `club_contact` | `ORGANISER_EMAIL` | Reply address when a trip has no contacts |
| `site_url` | `https://club.example` | Where emails send people |
| `timezone` | `Europe/London` | Times shown in emails |
| `late_window_hours` | 24 | Before a trip, when free places must be accepted |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, club time |
| `max_guests` | 1 | Guests per member per trip |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per address |
| `mail_sender` | `outbox` | The `MAIL_SENDER` environment variable overrides it |

The login link in emails is fixed as `https://club.example/login?token=...`
(see `CONTRACT.md`); change `LINK` in `club/auth.py` when the screens have a
real address.

## Mail

By default each email is a JSON file in `DATA_DIR/outbox/`; nothing is really
sent. To use a mail service, write a class with a `send(message)` method (see
`club/senders.py`) and set `MAIL_SENDER=module:Class`. Failed mail is retried
with growing gaps (for 3 days, or until it is pointless) and listed at
`GET /mail/failures`.

The wording is in `templates/`, one file per kind of email: a `Subject:` line, a
blank line, then the text. Words starting with `$` are filled in; keep them as
they are (write `$$` for a real dollar sign). Changes apply at once.

## Calls beyond `CONTRACT.md`

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `POST /trips/{id}/signup` with `guest_name` | member | Also adds a guest to an existing booking |
| `POST /trips/{id}/dropout` with `{"guest": true}` | member | Removes only the guest |
| `member_id` on signup, dropout, accept | organiser | Act for someone, e.g. who phoned |
| `description` and `contacts` on trips | organiser | `contacts` is a list of organiser ids |
| `reason` on cancel | organiser | Included in the email |
| `GET /trips?past=true` | member | Include past trips |
| `GET /members`, `PATCH /members/{id}` | organiser | Members may change their own name and phone |
| `POST /logout` | member | `{"everywhere": true}` for a lost phone |
| `GET /log` | organiser | Who did what; filter with `trip_id`, `member_id` |
| `GET /mail/failures` | organiser | Mail that has not gone |

## Choices we made that the committee may want to change

- Members can drop out at any time before the start.
- Organisers cannot put more people on a trip than it has places; raise the
  number of places instead.
- In the late window, someone not yet on the waiting list joins it if a person
  already waiting could take the free place; they can then accept it too.
- A changed date keeps everyone's booking, emails them and reminds them again.
- After a trip starts, only its contacts can be edited. A cancelled trip cannot
  be reopened; make a new one.
- Adding the address of a removed member brings their old record back.
- Organisers on a trip are emailed when someone with a place drops out late.
- Not built: payments, membership rules, attendance, emergency contacts, bulk
  import of members, and erasing a person's details.

## Running it

Everything is in `DATA_DIR`; `club.db` is the database. Back up the whole folder
daily. Restoring an old copy loses later sign-ups and may repeat some emails.
Problems are printed to the console, so keep that output, and have something
restart the server and check `/health`. Remove any `now.txt` in real use: it
overrides the clock.

## Code

| File in `club/` | What it holds |
|---|---|
| `bookings.py` | Places, waiting list and guest rules |
| `trips.py`, `members.py`, `auth.py` | Trips, membership, logging in |
| `reminders.py`, `notices.py`, `mail.py`, `senders.py` | Emails |
| `web.py` | Routes and startup |
| `db.py`, `config.py`, `clock.py`, `history.py` | Storage, settings, time, the log |

Tests (they start real servers on local ports):

    python3 -m unittest discover tests
