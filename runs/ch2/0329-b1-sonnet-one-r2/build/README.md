# Walking club trip sign-ups (back end)

Members sign up for trips, drop out and wait for places. Organisers run the trips.
Python 3.11 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.

## Settings

Environment:

| Name | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Required. Everything is kept under `DATA_DIR`. |
| `ORGANISER_EMAIL` | The first organiser. Needed when setting up a new server. |
| `AUTH` | `link` (default, emailed links) or `header` (trusts `X-Member-Email`). |
| `MAIL_SENDER` | A Python module with `send(message)`. Unset: mail is written to `DATA_DIR/outbox/`. |
| `IMPORT_FILE` | An export file to start an empty server from. |

**`AUTH=header` is only safe if the server can be reached solely through the login
system that sets the header.** Otherwise anyone can pose as any member.

`DATA_DIR/config.json` is optional. These are the defaults:

```json
{
  "timezone": "Europe/London",
  "club_contact": "",
  "late_window_hours": 24,
  "reminder_days": 2,
  "reminder_hour": 9,
  "guest_limit": 1,
  "login_link_days": 7,
  "session_days": 90,
  "login_links_per_hour": 3,
  "mail_retry_hours": 24
}
```

`guest_limit` is 0 or 1. An empty `club_contact` means the first organiser.
The server will not start with an invalid setting, and says which one.
**Restart it after changing a setting or an email.**

## Rewording the emails

Each kind of email is a file in `templates/`. The first line is `Subject: ...`, the
rest is the message. You can use `{name}`, `{title}`, `{starts_at}`, `{status}`,
`{position}`, `{guest_name}`, `{link}` and `{dropout_instructions}`;
`contact_notice.txt` can also use `{member_name}`. `login.txt` must keep `{link}`.
If a file is broken, the standard wording is sent and the running log says why.

## The rules

- First come, first served. A member and their guest go, or wait, together.
- A free place goes to the first person waiting who fits. A pair that doesn't fit
  keeps its place at the front.
- In the last `late_window_hours`, everyone waiting who fits is emailed, and the
  first to accept gets the place. A newcomer can't jump ahead of them.
- Reducing places never removes anyone. Organisers can't add people over the limit;
  raise the number of places first.
- Sign-ups and drop-outs close when the trip starts. A cancelled trip stays
  listed and can't be reopened.
- A reminder goes once, to those with a place; again if the start time changes.
- The club always has at least one organiser.

## Calls

`CONTRACT.md` lists the main ones. Calls other than health and login need
`Authorization: Bearer <session>` (or the header, with `AUTH=header`). A refusal is
`{"error": code, "message": sentence}`; the codes are in `club/errors.py`.

| Call | Who | Notes |
|---|---|---|
| `POST /logout`, `POST /logout/all` | anyone logged in | This device, or all. |
| `GET /members/me`, `PATCH /members/me` | anyone logged in | Own `name` and `phone`. |
| `GET /members` | organiser | Includes switched-off members (`active`). |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser`. |
| `POST /members/{id}/erase` | organiser | Switches off and wipes personal details. |
| `POST /trips/{id}/accept` | member | Take an offered place. |
| `DELETE /trips/{id}/guest` | member | Keeps your own place. |
| `GET /trips?past=true` | anyone logged in | Includes past trips. |
| `GET /log` | organiser | Who did what, and when. |
| `GET /mail/failures` | organiser | Mail that hasn't got through. |
| `GET /export` | organiser | Everything, as one JSON file. |

Organisers add `{"member_id": ...}` to signup, dropout, accept or guest removal to
act for someone else.

Each trip also has `starts_at_local` (club time), `cancelled`, `contacts` and `me`
(`going`, `waiting` with `position`, `offered` or `none`). Organisers also see
`waiting_count`. Change a trip's `contacts` (organisers' ids) with `PATCH /trips/{id}`.

## Looking after it

- **Backups:** the server makes none. Stop it and copy `DATA_DIR`. Restoring an old
  copy loses later sign-ups and may send some emails again.
- **Errors** go to the running log (standard error). Nothing alerts you if it stops.
- **The outbox** holds sent mail, including working login links and names. Keep it
  private and clear it out now and then; erasing a member does not change it.
- **Moving:** save `GET /export`, copy `config.json` and `templates/`, then start the
  new server with `IMPORT_FILE`. Members sign in again.
- **A mail service:** write a module whose `send(message)` takes a dict with `to`,
  `subject`, `body`, `kind` and, for trip mail, `reply_to` (a list). Raise an
  exception if it fails, and **set a timeout**: a call that hangs holds up all mail.
  After a crash, one message could be sent twice.

## Code and tests

`server.py` starts things. In `club/`: `api.py` (routes), `bookings.py` (places and
waiting list), `trips.py`, `members.py`, `auth.py`, `notify.py`, `wording.py` and
`mail.py` (email), `scheduler.py` (timed work), `db.py`, `transfer.py` (export and
import).

    python3 -m unittest discover -s tests

The tests run the service in one process, without opening a port.
