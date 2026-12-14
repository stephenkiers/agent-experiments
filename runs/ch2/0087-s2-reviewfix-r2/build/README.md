# Walking club trips: back end

Members sign up for trips, drop out and join waiting lists; organisers set trips
up and see who is coming. JSON over HTTP, Python 3 standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so whatever serves the screens must run on the
same machine or proxy to it (and provide HTTPS). `ORGANISER_EMAIL` creates the
first organiser when there are no members yet. Ask for a login link for that
address, then add everyone else.

**Python:** 3.10 or later, with the system's time zone data. Only 3.14 has been
tested.

**Mail** is written to `DATA_DIR/outbox/`, one JSON file each. Nothing is really
sent until a mail service is plugged in: see `club/mail.py` and the
`MAIL_SENDER` environment variable. A real sender should set `immediate = False`
so requests do not wait for it, should use `reply_to`, and should raise
`MailError` or `OSError` when it cannot send.

**Backups:** copy the whole of `DATA_DIR`, with the server stopped (or use
`sqlite3 club.db ".backup copy.db"`). Restoring an old copy loses later
sign-ups and may send some emails again.

**Problems.** Every request is logged with an id, which error replies also
carry (`request_id`). Organisers are emailed when an email is given up on or
`config.json` has a mistake. `GET /health` answers 503 if the timed work has
died. Nothing alerts anyone if the server stops, so run it under something that
restarts it.

**Locked out?** Set `ORGANISER_EMAIL` to an address you can read and restart.
It is made an organiser if the setting has changed, or if no organiser has ever
logged in at their current address.

## Settings: `DATA_DIR/config.json`

Created on first start. Changes apply without a restart. If an edit has a
mistake (including a misspelt setting), the last good settings stay in force,
even after a restart, and organisers are emailed. They are kept in
`config.last_good.json`.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for reminders |
| `late_window_hours` | 24 | Freed places are offered, not given, this close to the start |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out, club time |
| `guests_per_member` | 1 | Guests each member may bring on a trip |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per address |
| `club_contact` | empty | Where replies go if a trip has no contacts. Empty means all current organisers |
| `site_url` | `https://club.example` | Address of the screens, used in emails |

**Email wording** is in `templates/`, one file per kind of email. The first line
is the subject. Words starting with `$` are filled in; keep them as they are,
and write `$$` for a dollar sign. If a file has a mistake, that kind of email is
held, appears in the failures list, and goes out once the file is fixed.

## API

Every call except health and the two login calls needs
`Authorization: Bearer <session>`. Refusals are 4xx with
`{"error": "...", "request_id": "..."}`, worded so a screen can show them.
Unknown body fields are refused. Times are stored and sent in UTC;
`starts_at_local` and `at_local` give club time.

Lists are paged with `?limit=` and `?offset=`, and report `total`. `/log` uses
`?limit=` and `?before=`, returning the newest entries first time round.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `{"email"}`. Always the same reply |
| `POST /login` | anyone | `{"token"}` |
| `POST /logout` | member | `{"everywhere": true}` for a lost phone |
| `GET /members` | organiser | Includes removed members (`active: false`) |
| `POST /members` | organiser | Adding a removed member's address restores them |
| `PATCH /members/{id}` | organiser, or self | `name`, `phone`, `hidden`; organisers also `email`, `organiser` |
| `GET /members/{id}/removal` | organiser | What removing them would give up. Show this before deleting |
| `DELETE /members/{id}` | organiser | Switches off; returns `removed_bookings` |
| `GET /trips` | member | Upcoming; `?past=true` for all |
| `POST /trips` | organiser | `title`, `starts_at`, `places`; optional `details`, `contacts` |
| `GET /trips/{id}` | member | What is shown depends on who asks |
| `PATCH /trips/{id}` | organiser | Any of the fields above |
| `POST /trips/{id}/cancel` | organiser | Optional `reason` |
| `POST /trips/{id}/signup` | member | Optional `guest_name`; `replace_guest` to change it (and `old_guest_name` if several). Organisers: `member_id`, `over_limit`, `restore` |
| `POST /trips/{id}/dropout` | member | Optional `guest_only`; organisers `member_id` |
| `POST /trips/{id}/accept` | member | Take a late place; organisers `member_id` |
| `GET /log` | organiser | Who did what; `?trip_id=`, `?member_id=` |
| `GET /mail/failures` | organiser | |
| `POST /mail/failures/{id}/retry` | organiser | Try again now |
| `POST /mail/failures/{id}/dismiss` | organiser | Take it off the list |

**Removed the wrong person?** Add them again, then for each trip
`POST /trips/{id}/signup` with `{"member_id": ..., "restore": true}`. They get
their old place in the queue back. If their place has since been taken, add
`"over_limit": true` to give it back anyway.

## Decisions the committee might want to change

These were not specified, so they were chosen while building it.

**Places and waiting lists**
- Members can drop out until the trip starts. There is no sign-up opening or
  closing date, and no limit on trips per member.
- Late on, a free place goes only to a waiting party that fits, and only they
  are told. A newcomer or a late-added guest cannot take it ahead of them.
- Organisers can go over the limit, but only by sending `over_limit`.
- Organisers take up places like anyone else.
- A guest can be renamed, replaced or removed without losing the member's place.

**Trips**
- A new name, start time or details is emailed to everyone going or waiting.
  Bookings are kept. A new start time means a new reminder.
- A reminder that would fall after the start goes the day before instead.
- After the start, only the name, details and contacts can be edited. A cancelled
  trip cannot be reopened; make a new one.

**Members and email**
- Any organiser can do anything, except leave the club with no organiser.
- Members get an email confirming their own sign-ups and drop-outs. Unsent
  emails that are no longer true are withdrawn.
- A trip's contacts are emailed when a place comes free late, so they can phone
  people who do not read email.
- Other members see a guest as "Mary O. + guest". `hidden` leaves someone off
  that list altogether, and survives removal and re-adding.
- Failed mail is retried at growing intervals for three days. Correcting an
  address tries it again. Mail about a trip is dropped once the trip starts.
- The log is kept for three years, sent mail records for 30 days.

**Not built:** payments, emergency contacts or medical notes, attendance
records, bulk import, erasing a former member's personal details, and members
changing their own email address. Erasure is worth deciding soon, because UK
data protection law gives people the right to ask for it.

## Code and checks

    make check

runs lint (ruff), a strict type check (mypy) and all the tests. Install the two
tools with `pip install -r requirements-dev.txt`. `make test` runs the tests
alone, which need nothing installed and no network.

| Module in `club/` | What is in it |
|---|---|
| `api.py` | Routes, permissions, HTTP |
| `inputs.py`, `settings.py`, `config.py` | Checking what comes in |
| `bookings.py` | All the rules about places and waiting lists |
| `trips.py`, `members.py`, `auth.py`, `reminders.py` | The other rules |
| `notices.py`, `mail.py`, `templates.py` | Who is told, sending, wording |
| `store.py`, `db.py` | All the SQL |
| `limits.py` | Fixed limits |

`club.db` from the first version of this service is not read by this one. It was
never in use; delete the data folder if you tried it out.
