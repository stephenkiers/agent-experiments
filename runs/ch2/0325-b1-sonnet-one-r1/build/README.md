# Walking club trip bookings (back end)

Members sign up for trips, drop out and wait for places; organisers run the trips.
Python 3.9 or later, standard library only. JSON over HTTP, on 127.0.0.1.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

| Environment | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. Everything is kept under `DATA_DIR`. |
| `ORGANISER_EMAIL` | The first organiser. Needed when starting a new club. |
| `AUTH` | `link` (default): emailed login links. `header`: trust `X-Member-Email`. |
| `MAIL_SENDER` | A Python module with `send(message)`. Unset: write to `DATA_DIR/outbox/`. |
| `IMPORT_FILE` | An export to start from. Only read when `DATA_DIR` holds no club yet. |

**`AUTH=header` is only safe if the service can be reached solely through the login system
that sets the header.** Otherwise anyone can pose as any member.

The login link in emails is `https://club.example/login?token=...` (`LINK` in `club/auth.py`).
Change it to the address of the screens when they exist.

## Settings: `DATA_DIR/config.json`

All optional. Restart after a change. A bad value stops the start-up and names the setting.

| Setting | Default | |
|---|---|---|
| `timezone` | `Europe/London` | Used for every time in emails. |
| `club_contact` | first organiser | Gets replies for a trip with no contacts. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time. |
| `late_window_hours` | 24 | Freed places are offered, not given, this close to the start. |
| `guest_limit` | 1 | 0 or 1. |
| `login_link_days`, `session_days` | 7, 90 | |
| `login_links_per_hour` | 3 | Per address. |
| `mail_retry_hours` | 24 | |

## Email wording

`templates/<kind>.txt`: a `Subject:` line, then the body. Restart after editing. If a file is
broken, the standard wording is sent and a warning is logged.

Placeholders: `{name}` `{title}` `{starts_at}` `{status}` `{position}` `{guest_name}` `{link}`
`{dropout_instructions}`, and `{member_name}` in `contact_notice` only. `login` must keep `{link}`.

## The booking rules

- First come, first served. A freed place goes to the first person waiting.
- A member and guest need two places and wait together. They are passed over while only one is
  free, without losing their turn.
- In the late window everyone waiting who fits is emailed, and the first to accept gets the place.
- Nobody already waiting can be jumped by a newcomer.
- Lowering the places removes nobody; the trip is simply over-full.
- Once a trip has started nothing about it can change.

## Endpoints

Send `Authorization: Bearer <session>` on all but health and login. Refusals are
`{"error": code, "message": sentence}`. (O) means organisers only.

    GET  /health
    POST /login/request {email}        POST /login {token}
    POST /logout                       POST /logout/all
    GET  /members (O)                  POST /members (O) {email, name, phone, organiser}
    GET  /members/me                   PATCH /members/me {name, phone}
    PATCH /members/{id} (O)            DELETE /members/{id} (O)   switch off
    POST /members/{id}/erase (O)
    GET  /trips?past=true              GET /trips/{id}
    POST /trips (O) {title, starts_at, places}
    PATCH /trips/{id} (O) {title, starts_at, places, contacts}
    POST /trips/{id}/cancel (O)
    POST /trips/{id}/signup {guest_name, member_id}
    POST /trips/{id}/dropout | accept {member_id}
    DELETE /trips/{id}/guest {member_id}
    GET  /log (O)    GET /mail/failures (O)    GET /export (O)

`member_id` lets an organiser act for someone else.

## Looking after it

- **Back up `DATA_DIR` regularly**; the service does not. Restoring an old copy can lose recent
  bookings or send some emails twice. Copy it with the service stopped.
- Errors go to the running log. Nothing alerts anyone if the service stops.
- `DATA_DIR`, exports and the outbox hold personal details (the outbox also holds login links).
  Keep them private. Erasing a member does not reach old outbox files, backups or exports.
- **Moving to another machine:** save `GET /export`, start the new server with `IMPORT_FILE`,
  and copy `config.json` and `templates/` across. Members log in again. Old mail is not resent.
- With `MAIL_SENDER`, `message` has `to`, `subject`, `body`, `kind` and, for trip mail,
  `reply_to` (a list). Raise an exception on failure and it is retried. Give network calls a
  timeout, as mail is sent one at a time. A crash at the wrong moment can send one email twice.

## The code

| File | What is in it |
|---|---|
| `club/api.py` | Endpoints and who may call them |
| `club/bookings.py` | Places, waiting list, offers |
| `club/trips.py` | Trips, what each person sees, reminders |
| `club/members.py` | Members, switching off, erasing |
| `club/auth.py` | The two ways of knowing who is calling |
| `club/mail.py`, `club/templates.py` | Queue, sending, retries, wording |
| `club/transfer.py` | Log, export, import |
| `club/app.py` | Start-up, background worker, HTTP |

Tests (they start real servers on local ports): `python3 -m unittest discover tests`
