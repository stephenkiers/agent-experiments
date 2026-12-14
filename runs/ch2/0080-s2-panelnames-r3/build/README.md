# Walking club trip bookings

The back end for signing up to trips: places, guests, waiting lists, reminders and email.
Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=secretary@club.example python3 server.py
```

`ORGANISER_EMAIL` is used on the very first start, to create the first organiser (named
"Organiser"; change it with `PATCH /members/1`). The server listens on 127.0.0.1 only, so the
screens, and HTTPS, need to sit in front of it on the same machine.

## Running it

| In `DATA_DIR` | What it is |
|---|---|
| `club.db` | All the data (SQLite). |
| `config.json` | Settings, created on first start. Restart after changing it. |
| `outbox/` | Outgoing mail, when no `MAIL_SENDER` is set. |
| `server.log` | Errors and broken email templates. **Look here if something seems wrong.** |
| `now.txt` | For testing only: if present, the time in it is "now". |

**Backups are not made by the service.** Copy `DATA_DIR` regularly (stop the server first, or use
`sqlite3 club.db ".backup copy.db"`). Restoring an old copy loses later sign-ups and may send some
emails again. Nobody is told if the server stops.

### Settings (`config.json`)

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone, used in emails. |
| `club_contact` | first organiser | Where replies go if a trip has no contacts. |
| `late_window_hours` | 24 | Within this time of a trip, free places are offered, not handed out. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time. |
| `guest_limit` | 1 | Guests per member per trip: 0 or 1. |
| `login_link_days` | 7 | How long a login link works. |
| `session_days` | 90 | How long someone stays logged in. |
| `login_links_per_hour` | 3 | Per email address. |
| `mail_retry_minutes`, `mail_retry_hours` | 5, 24 | Retrying mail that fails. |

### Email wording

Each kind of email is a file in `templates/`: a `Subject:` line, a blank line, then the message.
Changes apply to the next email. Words in braces such as `{name}` are filled in; use only the ones
already in that file or listed for that kind in `club/templates.py`. If a file is broken, the
original wording (`club/original_templates/`, don't edit) is sent and a note goes in `server.log`.

### Using a real mail service

Set `MAIL_SENDER` to the name of a Python module (in this folder or on `PYTHONPATH`) with:

```python
def send(message):
    # message: {"to": str, "subject": str, "body": str, "kind": str, "reply_to": [str, ...]}
    # Raise an exception if it could not be sent. Use a network timeout.
```

## The booking rules

- First come, first served. A freed place goes to the first person waiting, automatically.
- A guest takes a place and never waits without their member. A member waiting for two places is
  passed over when only one is free, but keeps their position.
- In the last 24 hours, everyone waiting is emailed and the first to accept gets the place. Someone
  with a guest who accepts a single place goes without the guest.
- Organisers can act for a member, but cannot exceed a trip's places. Reducing places removes nobody.
- Nothing can be booked, changed or cancelled once a trip has started.
- Removing a member switches them off; history is kept. Adding the same email again restores them.

## API

JSON in and out. Log in with `POST /login/request` `{"email"}` then `POST /login` `{"token"}`; send
`Authorization: Bearer <session>` afterwards. A refusal is `{"error": code, "message": sentence}`.

| Call | Who | Body |
|---|---|---|
| `POST /logout`, `POST /logout/all` | anyone logged in | |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | any of the above |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` (`?past=true` for past ones too), `GET /trips/{id}` | anyone logged in | |
| `POST /trips` | organiser | `title`, `starts_at`, `places` |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `guest_name` (optional) |
| `POST /trips/{id}/dropout`, `POST /trips/{id}/accept` | member | |
| `DELETE /trips/{id}/guest` | member | |
| `GET /log`, `GET /mail/failures` | organiser | |

For the four booking calls (signup, dropout, accept, guest), an organiser may add `member_id` to act
for someone else.

## Code and tests

`club/bookings.py` holds the place and waiting-list rules; `trips.py` and `members.py` the records
and logins; `mail.py` delivery; `api.py` HTTP; `app.py` start-up and timed work.

```sh
python3 -m unittest discover tests
```
