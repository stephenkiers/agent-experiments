# Walking club trip service

The back end for signing up to club trips. Python 3.9 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` creates the first organiser on the first start. Errors are logged to
stderr, so run it under something that keeps that output and restarts it (systemd, say).
It listens on 127.0.0.1 only: put a web server with HTTPS in front of it.

The server refuses to start, saying why, if an environment variable or `config.json` is
invalid. If `ORGANISER_EMAIL` was mistyped, correct it and restart: it replaces the address
as long as no organiser has ever logged in.

`GET /health` answers `{"ok": true, "degraded": [...]}`; a non-empty list means something
needs attention (details for organisers at `GET /status`). It answers 503 if background work
has stopped, and the server should then be restarted.

## Settings

`DATA_DIR/config.json` is created on first start. Changes apply without a restart. An edit
with a mistake or an unknown setting name is not applied: the previous settings stay, and
`GET /status` says what is wrong. Fix it before the next restart.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | time zone for everything shown to people |
| `club_contact` | a current organiser | gets replies when a trip has no contacts |
| `site_url` | `https://club.example` | used in email links |
| `late_window_hours` | 24 | when places stop being handed out automatically |
| `late_offer_head_start_minutes` | 60 | how long late newcomers wait behind those already waiting |
| `reminder_days`, `reminder_hour` | 2, 9 | when reminders go, in club time |
| `guests_per_member` | 1 | guests each member may bring on a trip |
| `login_link_days` | 7 | how long a login link works |
| `session_days` | 90 | how long someone stays logged in |
| `login_links_per_hour` | 3 | per email address |
| `mail_retry_days` | 3 | minimum time failed mail is retried |
| `mail_retention_days` | 90 | how long finished mail records are kept |
| `log_retention_days` | 730 | how long the history is kept |

## Mail

By default each email is a file in `DATA_DIR/outbox/`. To use a mail service, write a sender
(see `club/senders.py`) and set the `MAIL_SENDER` environment variable. Wording is in
[`templates/`](templates/README.md).

Failed mail is retried, and trip news is retried at least until the trip starts. It is listed
at `GET /mail/failures`; what could not be delivered in time stays there with
`will_retry: false`, so organisers can see who did not hear. Correcting a member's address
sends their waiting mail to the new one.

## Rules worth knowing

- A free place goes to the first person waiting who fits. A member and guest move together.
- In the last 24 hours nothing moves by itself: everyone waiting is emailed (those whose
  guest does not fit are told so) and the first to accept gets the place.
- While someone waiting fits, a newcomer joins the list and can accept only after the head
  start (or half the time left, if shorter). Members cannot add a late guest then either.
- The trip's contacts are emailed about every late drop-out and freed place.
- Cutting a trip's places never removes anyone.
- Members get mail for things done to them, not for their own sign-ups and drop-outs.
- A new title or time is emailed to everyone on the trip; places are kept, and every change
  of time means a fresh reminder.
- Removing a member switches them off. Adding the same address again brings them back.
- Once a trip starts, only its title and contacts can be changed. Cancelling is final.

## Calls beyond CONTRACT.md

All except login need `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` brings or renames a guest. Organisers may add `member_id`, and `over_limit: true` to give a place on a full trip |
| `POST /trips/{id}/accept` | member | take a free place from the waiting list; organisers may add `member_id` |
| `POST /trips/{id}/dropout` | member | `guest_only: true` removes just the guest; organisers may add `member_id` |
| `PATCH /trips/{id}` | organiser | also takes `contacts`, a list of organiser ids |
| `GET /trips?past=true` | member | includes trips that have started |
| `POST /trips/{id}/cancel` | organiser | optional `reason`, emailed and logged |
| `GET /members`, `PATCH /members/{id}` | organiser | list and correct members, or change who is an organiser |
| `POST /logout` | member | `everywhere: true` for a lost phone (also cancels login links) |
| `GET /log` | organiser | who did what and when; `?trip_id=` and `?member_id=` filter, `?before=<id>` pages back |
| `GET /mail/failures` | organiser | mail that has not arrived |
| `GET /status` | organiser | rejected settings and failing background work |

Lists are capped and say `truncated: true` when there is more. A waiting booking that must
still wait to accept a late place includes `accept_from`.

## Backups

Everything is in `DATA_DIR`. Copy it with the server stopped, or use
`sqlite3 data/club.db ".backup copy.db"`. After restoring an old copy, sign-ups made since
are lost and some emails may be sent again.

## Checking changes

    python3 -m pip install -r requirements-dev.txt    # once
    ./check                                           # lint, strict type check, all tests

The tests alone need nothing installed: `python3 -m unittest discover tests`.

## Layout

| Module in `club/` | Holds |
|---|---|
| `web`, `handlers` | HTTP, and translating requests and replies |
| `parsing` | checks on all input |
| `bookings`, `trips`, `members`, `auth`, `reminders`, `mail_rules` | the club's rules |
| `notify`, `delivery`, `templates`, `senders` | email |
| `store` | all the SQL |
| `app`, `background`, `health` | wiring and timed work |
| `models`, `settings`, `limits`, `errors`, `clock`, `unit` | shared types and values |
