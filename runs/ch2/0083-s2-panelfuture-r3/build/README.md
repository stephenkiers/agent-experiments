# Walking club trip sign-ups

The back end for a club's trips: members sign up, drop out and wait for places; organisers set
trips up and see who is coming. It needs Python 3.9 or newer and nothing else to install.
(Windows also needs the `tzdata` package for time zones.)

## Starting it

    DATA_DIR=/var/lib/walking-club PORT=8080 ORGANISER_EMAIL=you@example.org python3 server.py

It listens on `127.0.0.1` only. To reach it from outside, put a web server that provides HTTPS
in front of it. `GET /health` answers once it is ready.

| Setting | Meaning |
|---|---|
| `DATA_DIR` | Folder holding everything the server saves. |
| `PORT` | Port to listen on. |
| `ORGANISER_EMAIL` | The first organiser. Needed on the very first start; leave it set afterwards, as it is the fallback `club_contact`. |
| `MAIL_SENDER` | How mail is sent. Default `outbox` (see below). |
| `IMPORT_FILE` | An export to start from (see "Moving"). |

The first organiser starts as "Organiser" with no phone number. Change that with
`PATCH /members/{id}`.

**Mail is not really sent yet.** Each email is written as a file in `DATA_DIR/outbox/`. To use a
mail service, write a small sender class as described at the top of `club/senders.py` and set
`MAIL_SENDER=module:ClassName`. Nothing else changes. Nothing deletes old outbox files, and they
contain login links and personal details, so keep that folder private.

## Settings the committee may change

`DATA_DIR/config.json` is created on first start. Edit it, then restart. A mistake stops the
server with a message saying what is wrong.

| Name | Default | Meaning |
|---|---|---|
| `club_name` | Walking Club | Used in emails. |
| `club_contact` | first organiser | Gets replies for trips with no contacts left. |
| `site_url` | https://club.example | Where the screens live; used in email links. |
| `timezone` | Europe/London | For every time written or shown to people. |
| `late_window_hours` | 24 | This close to a trip, free places are offered, not given. |
| `reminder_days`, `reminder_hour` | 2, 9 | The reminder goes this many days before, at this hour. |
| `guests_per_member` | 1 | Guests each member may bring on a trip. |
| `organiser_notice_hours` | 48 | This close to a trip, its contacts hear about changes. |
| `login_link_days` | 7 | How long an emailed link works. |
| `login_links_per_hour` | 3 | Limit per email address. |
| `session_days` | 90 | How long someone stays logged in. |
| `mail_retry_hours` | 24 | How long to keep retrying a failed email. |

## Rewording the emails

Each kind of email is a file in `templates/`: a `Subject:` line, a blank line, then the message.
Words starting with `$` are filled in (`$name`, `$trip`, `$when`); keep them as they are, and
write `$$` for a real dollar sign. Changes apply to the next email, with no restart. If a file
is missing or broken, the standard wording is sent and the problem is noted in the error record.

If `DATA_DIR/templates/` holds a file (which happens after moving a club with reworded emails),
it is used instead of the one in `templates/`, so edit that one.

## Looking after it

* **Check it is running.** Nobody is alerted if it stops.
* **Errors** are written to `DATA_DIR/errors.log`.
* **Failed emails** are listed at `GET /mail/failures`. Organisers are not told; check it.
* **Back up `DATA_DIR`.** The service makes no backups. Stop the server while copying it (or use
  `sqlite3 club.sqlite3 ".backup copy.sqlite3"`). Restoring an older copy loses later changes and
  may send some emails again.
* **Losing all organisers' email access:** there is no back door. Keep at least two organisers.

## Moving to another machine (or away)

1. As an organiser, save the reply of `GET /export` to a file. It holds everyone's phone numbers
   and email addresses, so treat it with care and delete it afterwards.
2. Stop the old server, so it sends nothing more.
3. Start the new one with an empty `DATA_DIR` and `IMPORT_FILE=/path/to/export.json`.
4. Everyone asks for a new login link. Logins are not moved.

If `DATA_DIR` already has data, the import is ignored with a warning. A `config.json` already in
the new folder is kept in preference to the exported settings.

## The API

All bodies are JSON. A refusal is a 4xx with `{"error": "..."}`. Send
`Authorization: Bearer <session>` on everything except `/health` and the two login calls. Times
are ISO 8601 with a timezone, for example `2027-05-01T08:00:00Z`.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | Same reply whether or not the address is known. |
| `POST /login` `{token}` | anyone | Returns `session`, `member_id`, `organiser`. |
| `POST /logout`, `POST /logout/everywhere` | logged in | |
| `GET /me` | logged in | |
| `GET /trips` (`?past=true` for old ones too) | logged in | |
| `GET /trips/{id}` | logged in | What you see depends on who you are. |
| `POST /trips/{id}/signup` `{guest_name?, member_id?}` | member | Send again to add or rename a guest; `""` removes. |
| `POST /trips/{id}/dropout` `{member_id?}` | member | |
| `POST /trips/{id}/accept` `{member_id?}` | member | Take a late free place. |
| `POST /trips` `{title, starts_at, places}` | organiser | |
| `PATCH /trips/{id}` `{title?, starts_at?, places?, contacts?}` | organiser | |
| `POST /trips/{id}/cancel` `{reason?}` | organiser | |
| `GET /members`, `GET /members/{id}` | organiser | |
| `POST /members` `{email, name, phone, organiser}` | organiser | |
| `PATCH /members/{id}` | organiser | |
| `DELETE /members/{id}` | organiser | Switches them off; history stays. |
| `POST /members/{id}/erase` | organiser | After removal: wipes name, email, phone. |
| `POST /members/{id}/logout` | organiser | Signs them out everywhere. |
| `GET /log` | organiser | Who did what, and when. |
| `GET /mail/failures`, `GET /export` | organiser | |

`member_id` lets an organiser act for someone else. When more than one guest is allowed, send
`guest_names` (a list). Erasing does not reach files already in the outbox, backups or earlier
exports.

## For programmers

`club/bookings.py` holds the rules about places and the waiting list; start there. `web.py` is
the HTTP layer, `app.py` wires things together and runs timed work, `mailer.py` is the queue and
`db.py` the storage (SQLite). Run the tests with `python3 -m unittest discover tests`.
