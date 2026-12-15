# Walking club trips service (back end)

Members sign up for trips, drop out, and join a waiting list when a trip is full.
Organisers set trips up and see who is coming. Members log in with a link emailed
to them. The service sends the emails, and reminders go out on time. The screens
are built separately, on top of the JSON API described in `CONTRACT.md`.

Python 3 standard library only.

## Running it

```
DATA_DIR=/var/lib/club PORT=8000 ORGANISER_EMAIL=secretary@example.org python3 server.py
```

- `PORT`: listens on 127.0.0.1 (default 8000).
- `DATA_DIR`: everything is saved here (default `./data`). Created if missing.
- `ORGANISER_EMAIL`: needed only the first time, when the data is created. That
  person becomes the first organiser. They then ask for a login link as usual.
- `MAIL_SENDER`: optional, see below.

Check it is up with `GET /health`. Errors are written to `DATA_DIR/error.log` and
also shown on the console.

## Where things are

| Path | What it is |
|---|---|
| `DATA_DIR/config.json` | The club's numbers (see below). Created on first start. Read at start-up. |
| `DATA_DIR/state.json` | All members, trips, sessions, the action log and failed mail. Written whole after every change. |
| `DATA_DIR/outbox/` | Each outgoing email as one JSON file: `to`, `subject`, `body`, `kind`, `reply_to`. |
| `DATA_DIR/error.log` | Problems: broken templates, mail that failed, timed work that failed. |
| `DATA_DIR/now.txt` | Optional. If present, its time (ISO 8601 UTC) is the current time. Used by the tests. |
| `templates/<kind>.txt` | The wording of each email. Read fresh each time mail is sent, so edits take effect at once. |
| `server.py` | Start-up: reads the environment, checks settings, starts the server and the timer. |
| `club/service.py` | The club's rules. Start reading here. |
| `club/web.py` | Routes and JSON. No rules. |
| `tests/test_club.py` | Behaviour tests. Run with `python3 -m unittest discover -s tests -v`. |

## Settings (`DATA_DIR/config.json`)

| Setting | Default | Meaning |
|---|---|---|
| `login_url` | `https://club.example/login` | Start of the link in login emails. |
| `login_link_days` | 7 | How long a login link works. |
| `session_days` | 90 | How long a login lasts. |
| `login_links_per_hour` | 3 | Login links sent to one address per hour. |
| `guest_limit` | 1 | Guests per member per trip: 0 or 1. |
| `late_window_hours` | 24 | Before this many hours, a free place is offered, not handed out. |
| `reminder_days` | 2 | Reminder goes out this many days before the trip. |
| `reminder_hour` | 9 | ...at this hour (0 to 23) in club time. |
| `timezone` | `Europe/London` | Club time, used for every time shown or sent. |
| `contact_notice_days` | 2 | Trip contacts get news this many days before a trip. |
| `empty_place_alert_hours` | 6 | Contacts are told of free places this many hours before the start. |
| `mail_retry_hours` | 24 | Failed mail is retried for this long, then left on the failures list. |
| `club_contact` | null | Address used for replies when a trip has no contacts left. |

A mistake in this file (unknown key, wrong type, bad time zone) stops the server
from starting, and the message says which line is wrong. Changes take effect after a restart.

## Emails and the mail sender

Every email is written to the templates folder as `templates/<kind>.txt`. The first
line is `Subject: ...`, then a blank line, then the body. Placeholders are
`$name`, `$trip_title`, `$starts_at`, `$old_starts_at`, `$meeting_point`, `$link`,
`$position`, `$reason`, `$member_name` and `$news`. Use `$$` for a dollar sign.

If a template is broken, the standard wording (built into `club/wording.py`) is
sent instead and the problem is written to `error.log`. Missing template files are
recreated from the standard wording at start-up.

Mail goes to `DATA_DIR/outbox/` unless `MAIL_SENDER` names a Python module with a
`send(message)` function. When a real mail service arrives, write that module and set
`MAIL_SENDER` to its name. The module is imported at start-up, so a bad name stops the
server. If `send` raises an exception, the message is kept and retried after 1 minute, then
2, 4, and so on, up to 2 hours apart, until `mail_retry_hours` have passed since the first
failure. Failed mail is listed at `GET /mail/failures`. Reminders and offers that are
no longer wanted (the trip has started or been cancelled, or the person has dropped out)
are dropped rather than retried.

## Choices the client left to us

The client's answers to the questions in `ANSWERS.md` settled most of the rules. Where
they said "your call", these are the choices made, so the committee can revisit them:

- **Names.** Members see each other as "First L." Erased members show as "Former member".
  Organisers see full names and phone numbers. Hidden members are left off other members'
  going lists but still counted.
- **Who is on the trip list.** `GET /trips` shows trips that have not started yet, soonest
  first. `?past=true` adds the past ones. Cancelled trips appear in both.
- **Signing up and dropping out.** A sign-up for a trip with places free is confirmed at
  once. In the last 24 hours, people who join while others are waiting join the list too,
  and are offered the free place by email. A guest needs a second place. If the first person
  waiting needs two places and only one is free, the next person who needs one gets it, and the
  first person keeps their place in the queue.
- **Accepting.** `POST /trips/{id}/accept` is allowed only while a place is free and the person
  fits. An organiser can act for a member by passing `member_id`.
- **Offers.** Each waiting person is emailed a place offer once. When the last free place goes,
  everyone who was offered is told it is gone, and offers start again the next time a place frees.
- **Changes.** Changing the time emails everyone going or waiting, with old and new times, and
  reminders are re-sent for the new date. Changing the title, meeting point or description sends
  nothing. Changing the places emails only people who get a place or are offered one.
  A trip cannot be changed once it has started or been cancelled.
- **Cancelling.** Everyone going or waiting is emailed, with the reason if one is given. The
  trip stays listed with `cancelled: true` and keeps its list of members.
- **Removing and erasing.** Removing a member ends their logins and login links, takes them off
  future trips (and their guest) and off the contacts of every trip, and sends them no email.
  Erasing also clears their name, email and phone and drops any mail still queued to that address.
  Adding a removed address again switches the old record back on, with its history. Its lost places
  are not restored.
- **Contact news.** Trip contacts get news in the notice window when someone drops out (including
  by removal), is promoted, or a place is offered round.
- **The log.** `GET /log` shows who did what and when, oldest first. Emails in it are looked up
  when it is read, so an erased person shows as `null`.
- **Login.** Asking for a link gives the same reply whether or not the address is a member.
  Malformed addresses get a 400. Tokens are stored only as SHA-256 digests.
- **Errors.** Unknown routes, and known routes with the wrong method, get `404 not_found`. Extra JSON
  fields are ignored.
- **Storage.** `state.json` is written whole and atomically after every change. A change that fails
  is rolled back, and no mail from it is sent.
- **Backups.** None are made by the service. Restoring an old copy loses recent changes, and some
  mail may be sent again.

## What is not covered yet

- Nothing here sends mail to a real service. Only the outbox is written.
- No screens: the front end is someone else's job.
- Trip capacity counts seats. A guest counts as a seat, the same as a member.
- Monitoring: nothing alerts anyone when the server stops. Someone has to check that it is up and read `error.log`.
