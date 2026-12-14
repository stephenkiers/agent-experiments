# Walking club trip bookings (back end)

    ORGANISER_EMAIL=you@club.example DATA_DIR=./data PORT=8000 python3 server.py

Python 3.9 or later, standard library only. `ORGANISER_EMAIL` matters on the very first start only.
The server listens on 127.0.0.1; put a web server with HTTPS in front of it.

## Settings

`DATA_DIR/config.json` is created on first start. Fill in `club_contact`. Restart after any change;
a wrong value stops the server and names the setting.

| Setting | Standard | Meaning |
|---|---|---|
| `late_window_hours` | 24 | Before a trip, free places go to whoever accepts first |
| `claim_hours` | 24 | How long a single place is held for a member with a guest |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `timezone` | Europe/London | For every time sent to people |
| `club_contact` | empty | Reply address when a trip has no contacts, and for login emails |

## Email

The words are in `templates/`: one file per kind of email (`Subject:` line, blank line, text) and
`phrases.txt` for the sentences that depend on the situation. Changes apply to the next email; a
missing or broken file falls back to the standard wording and is reported in the server's log.

Emails are written to `DATA_DIR/outbox/`. For a real mail service, add a sender class to
`club/mail.py` and set the `MAIL_SENDER` environment variable to its name.

## API

JSON, with `Authorization: Bearer <session>` except for health and login. `CONTRACT.md` has the
core calls. Also:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` adds or renames a guest; `"guest_name": null` removes them |
| `POST /trips/{id}/accept` | member | Take a free or held place |
| `member_id` in signup, dropout, accept | organiser | Acts for that member |
| `PATCH /trips/{id}` | organiser | Also `description` and `contacts` (organisers' ids) |
| `GET /trips?past=true` | member | Includes past trips |
| `GET /members`, `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser` |
| `POST /logout`, `POST /logout/all` | member | This device, or everywhere |
| `GET /log` | organiser | Who did what, and when |
| `GET /mail/failures` | organiser | Mail not yet delivered |

## Running it

Errors go to the server's output; nobody is emailed about them, so keep that log. There are no
built-in backups: copy `DATA_DIR` daily (with the server stopped, or using SQLite's `.backup` for
`club.sqlite3`). Restoring an old copy can lose recent sign-ups and send some emails again.

## Code and tests

`club/bookings.py` holds the waiting-list rules; start there. `python3 -m unittest discover tests`
runs one test per example in `CASES.md` (`test_cases.py`) and further rules (`test_rules.py`).
The tests start a real server; where local ports can't be opened they drive the same request
handler over a socket pair instead.
