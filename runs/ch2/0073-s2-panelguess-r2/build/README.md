# Walking club trip bookings

Back end only: JSON over HTTP. Python 3 (3.9 or later), standard library only.

    DATA_DIR=./data PORT=8000 ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` creates the first organiser on the first start. Then ask for a login link
(`POST /login/request`), and add your name and phone with `PATCH /members/{id}`.

## Running it

- **Mail is not really sent yet.** Each email is written to `DATA_DIR/outbox/` as JSON.
- **Check it is up** with `GET /health`. Nobody is told if it stops.
- **Errors** are in `DATA_DIR/server.log`.
- **Back up** the whole `DATA_DIR` daily, with the server stopped (or copy the database with
  `sqlite3 data/club.db ".backup copy.db"`). The service makes no backups. Restoring an old copy
  loses later changes and may send some emails again.
- It listens on 127.0.0.1 only. To reach it from elsewhere, put a web server with HTTPS in front.
- Erasing a member does not touch email already written to `outbox/`, or your backups.

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after changing it. A bad value stops the server with a message.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | Within this time of a trip, free places are offered, not handed out |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder goes this many days before, at this hour (club time) |
| `empty_place_alert_hours` | 6 | Tell the contacts if an offered place is still empty |
| `timezone` | `Europe/London` | Used for everything sent and shown |
| `club_contact` | "" | Reply address when a trip has no contacts; empty means the first organiser |
| `MAIL_SENDER` | `outbox` | How mail is sent; an environment variable of the same name wins |

## Rewording emails

One file per email in `templates/`: a `Subject:` line, a blank line, the message. Changes apply to
the next email. Words starting `$` are filled in; keep the ones you want, and write `$$` for a
dollar sign. If a file is missing or broken (for example a misspelt `$word`, or the login email
without `$link`), the built-in wording is used and `server.log` says why.

Every email can use `$name`, `$email`; trip emails also `$title`, `$when`.

| File | Sent when | Also has |
|---|---|---|
| `login` | a login link is asked for | `$link` |
| `welcome` | a member is added | |
| `signed_up`, `waiting` | someone gets a place / joins the waiting list | `$guest_line`, `$by_line`; `waiting`: `$position`, `$free_line` |
| `promoted` | moved up from the waiting list | `$guest_line` |
| `guest_changed`, `guest_removed`, `dropped_out` | their booking changes | `$by_line`; `guest_changed`: `$guest_line` |
| `place_free`, `place_gone` | a late place is offered / taken | `place_free`: `$guest_line` |
| `reminder` | before the trip | `$guest_line` |
| `time_changed`, `cancelled` | the trip moves / is cancelled | `$old_when` / `$reason_line` |
| `late_dropout`, `place_still_empty` | to the trip's contacts | `late_dropout`: `$change`, `$free_line` |

## Using a real mail service

Write a class taking the data folder, with `send(message, key)` that raises if it fails, and set
`MAIL_SENDER=your_module:YourClass`. `message` has `to`, `subject`, `body`, `kind` and `reply_to`
(a list). `key` stays the same across retries: pass it to the service if it can ignore repeats.
Give network calls a timeout. Failed mail is retried for up to 24 hours and listed at
`GET /mail/failures`.

## API

All calls except `/health`, `/login/request` and `/login` need `Authorization: Bearer <session>`.
Refusals are a 4xx status with `{"error": "plain message"}`. Times are ISO 8601 UTC.
"Org." means organisers only.

| Call | Body / notes |
|---|---|
| `POST /login/request`, `POST /login` | `{email}` then `{token}` |
| `POST /logout`, `POST /logout/all` | this device / everywhere |
| `GET /me` | your own details |
| `GET /members`, `GET /members/{id}` | org. |
| `POST /members` | org. `{email, name, phone?, organiser?}` |
| `PATCH /members/{id}` | org. any of `name, phone, email, organiser, hidden` |
| `DELETE /members/{id}` | org. switches the member off |
| `POST /members/{id}/erase`, `.../signout` | org. wipe a removed member / lost phone |
| `GET /trips` (`?past=1`), `GET /trips/{id}` | what you see depends on who you are |
| `POST /trips` | org. `{title, starts_at, places}` |
| `PATCH /trips/{id}` | org. any of `title, starts_at, places, contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | org. `{reason?}` |
| `POST /trips/{id}/signup` | `{guest_name?}`; repeat with a name to add or rename a guest |
| `POST /trips/{id}/remove-guest`, `.../dropout`, `.../accept` | |
| `GET /log`, `GET /mail/failures` | org. |

Organisers can add `member_id` to `signup`, `remove-guest`, `dropout` and `accept` to act for
someone who phones. A trip includes `starts_at_local` and `you`
(`status`: `going`, `waiting` or `not_signed_up`; `position`; `can_accept`; `guest_name`).

## Decisions worth knowing

- Organisers can't exceed the limit; raise `places` instead. Cutting places removes nobody.
- A hidden member is left out of the list other members see, but still takes a place.
- Trips can't be edited once started or cancelled. There is no drop-out deadline.
- With `reminder_days` 0, a trip starting before `reminder_hour` is reminded the day before.

## Code

| File in `club/` | What is in it |
|---|---|
| `bookings.py` | Places, waiting list, late offers, reminders: the rules |
| `trips.py`, `members.py`, `accounts.py` | Trips, the membership list, logging in |
| `routes.py`, `web.py` | Endpoints and HTTP |
| `notify.py`, `wording.py`, `mail.py` | Composing, wording and delivering email |
| `scheduler.py` | Timed work |
| `db.py`, `app.py`, `config.py`, `clock.py`, `fields.py`, `history.py` | Support |

Each request and each timer step is one database transaction under one lock, so two people can't
get the last place. Email is queued in that same transaction and delivered afterwards.

## Tests

    python3 -m unittest discover tests
