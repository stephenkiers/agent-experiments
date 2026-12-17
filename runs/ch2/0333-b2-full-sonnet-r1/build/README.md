# Walking club trip sign-up

The back end only: JSON over HTTP. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1. To put it on the internet, run it behind a web server that provides HTTPS.

## Environment

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. |
| `ORGANISER_EMAIL` | The first organiser. Needed on the first start only. |
| `MAIL_SENDER` | An importable Python module with `send(message)`. Unset: mail is written to `DATA_DIR/outbox/`. |
| `AUTH` | `link` (default): emailed login links. `header`: trust `X-Member-Email`. |
| `IMPORT_FILE` | An export file, used only to fill a new, empty server. |

**`AUTH=header` is only safe if nothing but the national login system can reach the server.**
Anyone else who can reach it can pose as any member.

`message` for a mail module is a dict with `to`, `subject`, `body`, `kind`, and (except for login
links) `reply_to`, a list of addresses. Raise an exception if it cannot be sent; give your
network calls a timeout. A crash during sending can send that one email twice.

## Settings: `DATA_DIR/config.json`

Written with the standard values on first start. **Restart after changing it.** An invalid value
stops the server from starting, and the message names the setting.

| Setting | Standard | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone. |
| `club_contact` | `null` | Gets replies if a trip has no contacts. `null`: the first organiser. |
| `late_window_hours` | 24 | Before a trip, freed places are offered instead of given. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes. |
| `guest_limit` | 1 | Guests per member: 0 or 1. |
| `login_link_days` | 7 | How long a login link works. |
| `session_days` | 90 | How long a login lasts. |
| `login_links_per_hour` | 3 | Per email address. |
| `mail_retry_hours` | 24 | How long a failed email is retried. |

## Email wording

One file per kind of email in `templates/`. The first line is `Subject: ...`, the rest is the body.
Restart after editing. If a file is broken, the standard wording is sent and the log says why.

Placeholders: `{name}` `{title}` `{starts_at}` `{status}` `{position}` `{guest_name}` `{link}`
(login only, and required there) `{dropout_instructions}` `{member_name}` (`contact_notice` only).
To write a real curly bracket, double it: `{{`.

## Rules

- Places go first come, first served. A member and guest go, or wait, together.
- A freed place goes to the first person waiting who fits. A pair needing two keeps its spot.
- In the late window those who fit are offered the place and the first to accept gets it.
- Fewer places never removes anyone; the trip is just over-full.
- Removed members are switched off, not deleted. Erasing also wipes their name, email, phone
  and guest names. Emails already in `outbox/` or in old backups are not touched.

## The API

All calls except health and login need `Authorization: Bearer <session>`. Organiser-only calls
are marked *. Organisers add `{"member_id": n}` to act for someone else.

| Call | Notes |
|---|---|
| `GET /health` | |
| `POST /login/request`, `POST /login` | `{"email"}`, then `{"token"}` |
| `POST /logout`, `POST /logout/all` | This device, or all |
| `GET`/`PATCH /members/me` | Own name and phone |
| `GET`/`POST /members`*, `PATCH`/`DELETE /members/{id}`* | |
| `POST /members/{id}/erase`* | |
| `GET /trips[?past=true]`, `GET /trips/{id}` | |
| `POST /trips`*, `PATCH /trips/{id}`*, `POST /trips/{id}/cancel`* | `contacts` is a list of organiser ids |
| `POST /trips/{id}/signup` | Optional `guest_name`; repeat it to add a guest later |
| `POST /trips/{id}/dropout`, `POST /trips/{id}/accept` | |
| `DELETE /trips/{id}/guest` | |
| `GET /log`*, `GET /mail/failures`*, `GET /export`* | |

For the screens: each trip has `me.status` (`going`, `waiting`, `offered` or `none`), with
`me.position` when waiting. `starts_at` is UTC; `starts_at_local` is club time. Refusals are
`{"error": "<code>", "message": "<sentence to show>"}`.

## Looking after it

- **Back up** `DATA_DIR` often. Stop the server to copy it, or copy `club.db` with
  `sqlite3 club.db ".backup copy.db"`. Restoring an old copy loses recent sign-ups and may
  send some emails again.
- **Errors** go to the console. Nothing alerts anyone if the server stops, so run it under
  something that restarts it (systemd, for example).
- **Moving:** an organiser saves `GET /export`; start the new server with `IMPORT_FILE`. Copy
  `config.json` and `templates/` across yourself. Members log in again.

## Code and tests

`club/bookings.py` holds the places and waiting-list rules; `club/api.py` lists every route.

    python3 -m unittest discover tests
