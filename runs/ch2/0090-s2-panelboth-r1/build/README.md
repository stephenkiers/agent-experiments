# Walking club trip bookings

The back end for booking places on club trips: sign-up, drop-out, waiting list, emailed
login links and reminders. Python 3.9 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only; put a web server in front for the outside world.

| Environment | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. |
| `ORGANISER_EMAIL` | The first organiser. Needed only on a new, empty server. |
| `MAIL_SENDER` | A Python module with `send(message)`. Unset: mail is written to `DATA_DIR/outbox/`. |
| `AUTH` | `link` (default) or `header` (see below). |
| `IMPORT_FILE` | An export to load into a new, empty server. |

## Settings the committee can change

`DATA_DIR/config.json` is written with the defaults on first start. **Restart after editing.**
A bad value stops the service starting, and the message names the setting.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | This close to a trip, free places are offered rather than given out. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time. |
| `guest_limit` | 1 | Guests per member: 0 or 1. |
| `timezone` | Europe/London | Times in emails. |
| `club_contact` | first organiser | Gets replies for a trip with no contacts. |
| `login_link_days`, `session_days` | 7, 90 | How long links and logins last. |
| `login_links_per_hour` | 3 | Per address. |
| `mail_retry_hours` | 24 | How long a failing email is retried. |

## Rewording emails

Edit `templates/<kind>.txt`: a `Subject: ...` line, then the message. Restart afterwards.
Placeholders: `{name}` `{title}` `{starts_at}` `{status}` `{position}` `{guest_name}` `{link}`
`{dropout_instructions}` `{member_name}`. `login.txt` must keep `{link}`. If a file is broken,
the standard wording (in `club/wording.py`) is sent and the log says why.

## How places work

* A booking is one place, or two with a guest. The two are never split.
* A free place goes to the first person waiting who fits. Anyone skipped keeps their spot.
* In the late window, those waiting who fit are emailed and the first to accept gets it.
  Newcomers cannot jump ahead of them.
* Nobody is ever removed by the service. Reducing places can leave a trip over-full.

## API

JSON in and out. Log in with `POST /login/request {email}`, then `POST /login {token}`, and send
`Authorization: Bearer <session>`. Refusals are `{"error": code, "message": sentence}`.

| Anyone logged in | Organisers |
|---|---|
| `GET /trips[?past=true]`, `GET /trips/{id}` | `POST /trips`, `PATCH /trips/{id}`, `POST /trips/{id}/cancel` |
| `POST /trips/{id}/signup {guest_name?}` | `GET /members`, `POST /members`, `PATCH /members/{id}` |
| `POST /trips/{id}/dropout`, `.../accept` | `DELETE /members/{id}`, `POST /members/{id}/erase` |
| `DELETE /trips/{id}/guest` | `GET /log`, `GET /mail/failures`, `GET /export` |
| `GET /members/me`, `PATCH /members/me {name?, phone?}` | |
| `POST /logout`, `POST /logout/all` | |

Organisers may add `member_id` to the booking calls to act for someone who phones.

## Looking after it

* **Back up `DATA_DIR`.** The service makes no backups. Restoring an old copy can lose recent
  sign-ups or send some emails again. Copy the database with the server stopped.
* **Errors** go to the terminal (stderr). Nothing alerts anyone if the service stops.
* **Moving it:** save `GET /export`, copy `config.json` and `templates/`, and start the new
  server with `IMPORT_FILE`. Members log in again.
* **`MAIL_SENDER`:** `message` has `to`, `subject`, `body`, `kind` and sometimes `reply_to`
  (a list). Raise an exception to have it retried, and give your network calls a timeout:
  mail is sent one at a time. After a crash, one message could be sent twice.
* **`AUTH=header`** trusts the `X-Member-Email` header. Use it **only** if the server cannot be
  reached except through the login system that sets it, or anyone can pose as a member.

## Code

`server.py` starts `club/app.py`. `api.py` is the endpoints, `bookings.py` the place and waiting
list rules, `trips.py` and `members.py` the records, `notices.py`, `mail.py` and `wording.py`
the email, `reminders.py`, `auth.py`, `transfer.py` (export and import) and `db.py` (SQLite).

Tests (they start real servers on local ports): `python3 -m unittest discover -s tests`
