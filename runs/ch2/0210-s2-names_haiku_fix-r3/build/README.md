# Walking club sign-up service

The back end for trip sign-ups: members sign up, drop out and join waiting lists;
organisers set up trips and see who is coming. Members log in with a link emailed to
them. The screens are built separately on top of the JSON API in `CONTRACT.md`.

Python 3.9+ standard library only. No install step.

## Running it

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=secretary@example.org python3 server.py
```

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on, on 127.0.0.1. Default 8000. |
| `DATA_DIR` | Where everything is saved. Default `data/` in the repository. Created if missing. |
| `ORGANISER_EMAIL` | Required on the very first start, when the data is empty. That address becomes the first organiser. Afterwards it is ignored. |
| `MAIL_SENDER` | How email is sent. Unset writes files to `DATA_DIR/outbox/`. See "Email" below. |

If the server cannot start (a bad setting, an unreadable data file, a missing
`ORGANISER_EMAIL` on a first start) it prints what to fix and exits with status 1.
Errors while running are written to `DATA_DIR/server.log`.

`GET /health` answers 200 once the server is listening.

## Layout

```
server.py              entry point: python3 server.py
walkclub/
  app.py               startup: loads settings, data and mail, starts the listener and the worker
  web.py               HTTP: routes, JSON in and out, error replies
  club.py              the rules: members, trips, places, waiting lists, logins, the log
  config.py            DATA_DIR/config.json: the club's numbers, validated at startup
  store.py             the data file (data.json), saved whole and atomically after each change
  mail.py              MAIL_SENDER, failed-mail records and retries
  mailtext.py          fills in the wording from templates/
  default_templates.py the built-in wording, used if a template is missing or broken
  timeutil.py          ISO 8601 times and the clock (DATA_DIR/now.txt, for tests)
  emails.py            what a valid address is, and when two are the same member
templates/             the wording of every email: one text file per kind, for the secretary to edit
tests/                 unit-style tests (no sockets) and an end-to-end test over HTTP
```

`club.py` is where a change to a rule belongs. Every change happens under one lock and is
saved before the reply is sent, so a reply always reflects what is on disk.

## Settings: `DATA_DIR/config.json`

Created with these defaults on first start. Changes take effect after a restart.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time. Used for every time shown or sent (24-hour HH:MM). |
| `late_window_hours` | 24 | In this window before a trip, a freed place is offered to everyone waiting rather than given out. |
| `reminder_days` | 2 | Reminders go out this many days before the trip... |
| `reminder_hour` | 9 | ...at this hour, 0 to 23, club time. |
| `guest_limit` | 1 | Guests per member per trip: 0 or 1. |
| `login_link_days` | 7 | How long an emailed login link works. |
| `session_days` | 90 | How long a login lasts. |
| `login_links_per_hour` | 3 | Login links an address can be sent per hour (members or not). |
| `mail_retry_minutes` | 5 | Gap between retries of a failed email. |
| `mail_retry_hours` | 24 | Retries stop this long after the first failure. The mail stays on the failures list. |
| `club_contact` | `null` | Address for replies on a trip with no organisers left. `null` means the first organiser's. |
| `site_url` | `https://club.example` | Where login links point: `<site_url>/login?token=...`. |

A file with an unknown setting name, or a value out of range, stops the server and says
which setting is wrong.

## Email

Each email is one file in `DATA_DIR/outbox/` (unless `MAIL_SENDER` says otherwise):

```json
{"to": "ann@example.com", "subject": "...", "body": "...", "kind": "reminder",
 "reply_to": ["organiser@example.com"]}
```

`kind` is one of `login`, `reminder`, `welcome`, `signed_up`, `waiting`, `dropped_out`,
`promoted`, `offer`, `guest_changed`, `time_changed`, `cancelled`, `late_dropout`.

**Changing the mail service:** set `MAIL_SENDER` to an importable module name. The module
needs a `send(message)` function, where `message` is the dict above. It may raise any
exception to report failure; the service then keeps the mail, retries it, and lists it at
`GET /mail/failures`. The action that caused the mail still goes through.

**Wording:** `templates/<kind>.txt`. The first line is `Subject: ...`, then a blank line,
then the body. Placeholders are `{name}`, `{trip_title}`, `{trip_time}`, `{old_time}`,
`{position}`, `{link}`, `{guest_name}`, `{dropped_name}` and `{waiting_list}`. A template is
read again for each email, so an edit applies to the next email sent. If a template is
missing, or uses a placeholder its kind does not have, the built-in wording
(`walkclub/default_templates.py`) is sent instead and the problem is logged.

Reminders are sent once per member per trip time. A member who gets a place after the
reminder time gets it straight away. Moving a trip's time sends a fresh reminder for the
new time.

## Tests

```sh
python3 -m unittest discover -s tests -t .
```

`tests/test_club.py` drives the service in-process and needs no network. `tests/test_http.py`
starts `server.py` and talks to it over a real socket; it needs permission to listen on
127.0.0.1.

## Choices made where the client did not say

These are the calls the code makes. Each is a single place to change.

- **Logs.** The history uses the action names the client listed. Joining the waiting list is
  logged as `signed_up`, because the client's list has no separate action for it.
- **Offers.** A waiting member who has been offered a place sees `"me": {"status": "offered"}`
  and no position. Replies to sign-up return `{"status": "waiting", "position": n}` as the
  contract says.
- **Late dropouts.** The organisers are emailed only when a member who held a place drops out
  in the late window. Waiting-list drop-outs do not need phoning about.
- **Reminders after the trip starts.** Not sent. A reminder that was due while the server was
  down is sent on restart, but only if the trip has not started.
- **Removing a member.** Their bookings on trips that have not started are removed, and they
  are taken off those trips' contacts. Past trips keep them. No email is sent.
- **Switched-off members.** Their login links and sessions are ended. Adding the address
  again brings the old record back with its history, and the member is sent a welcome email.
- **Organisers.** The club must always have one. Demoting an organiser takes them off the
  contacts of future trips.
- **Guests.** A member with a place can add a guest if there is room and no one waiting could
  use it. A waiting member can add one if the trip has a free place. Guest changes are emailed
  to the member. A guest is removed with `DELETE /trips/{id}/guest`.
- **Login links.** Reusable until they expire. A new link does not cancel older ones. Sessions
  do not extend when used.
- **Failed mail** is retried every `mail_retry_minutes` for `mail_retry_hours`, then kept
  on the list marked `retrying: false`.
- **Refusals.** 400 for a bad request (including unknown fields), 401 for no or ended login,
  403 for organiser-only calls, 404 for unknown numbers, 409 for a state conflict (for
  example `trip_started`, `no_place_free`, `email_taken`, `last_organiser`).
- **Times.** Stored and returned in UTC as `2027-05-01T08:00:00Z`. Times without a zone are
  read as UTC. Time zone names need the system's zone database (`zoneinfo`).
- **Trip list.** Upcoming trips first, earliest first. `?past=true` adds started trips in the
  same order. Cancelled trips stay in the list.
- **The first organiser** is named "Organiser" until someone corrects it with `PATCH /members/{id}`.
