# Walking club trip sign-ups

The back end for signing up to club trips: waiting lists, guests, emailed login
links, confirmations and reminders. JSON over HTTP, Python 3.9+ standard library.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. To reach it from elsewhere, put a web server with
HTTPS in front of it.

| Variable | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Where to listen, and where everything is kept. |
| `ORGANISER_EMAIL` | The first organiser. See "If the organisers are gone". |
| `IMPORT_FILE` | An export to load into an empty server. |
| `MAIL_SENDER` | How mail is sent (can also be set in `config.json`). |

Errors are printed on screen. Nobody is emailed about them, so whoever runs the
server needs to watch it and restart it if it stops. It makes no backups: copy
`DATA_DIR` regularly. Restoring an old copy loses later sign-ups and may send
some emails again.

## Settings: `DATA_DIR/config.json`

Written with the standard values on first start. Edit, then restart. A setting
that makes no sense stops the server with a message naming it.

| Setting | Standard | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for reminders. |
| `late_window_hours` | 24 | Before a trip, free places are offered, not given. |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes. |
| `guests_per_member` | 1 | Guests a member may bring to a trip. |
| `login_link_days`, `session_days` | 7, 90 | How long a link and a login last. |
| `login_links_per_hour` | 3 | Per email address. |
| `mail_retry_minutes`, `mail_retry_hours` | 15, 24 | Retrying failed mail. |
| `club_name` | `Walking Club` | Used in emails. |
| `club_contact` | empty | Replies go here if a trip has no contacts. **Fill this in.** |
| `site_url` | `https://club.example` | Address of the screens, used in links. |

## Rewording emails

Each kind of email is a file in `templates/`. The first line is `Subject: ...`,
then a blank line, then the message. Restart after editing.

Words in `{braces}` are filled in. All trip emails can use `{name}`, `{club}`,
`{site}`, `{trip}`, `{when}`, `{who}` (who made the change) and `{party}` ("you"
or "you and your guest Sam"). Keep the words already in a file and add only these:
a file using an unknown word is ignored, with a message on screen, and the
standard wording is sent. `login.txt` must include `{link}`.

## How booking works

- A member and their guest take a place each, and are never split.
- The waiting list is first come, first served. A pair that does not fit in one
  free place is passed over but keeps its turn.
- Until the last 24 hours a free place goes to the next person automatically.
  After that everyone waiting is emailed and the first to accept gets it. The
  trip's contacts are told, with phone numbers, so they can ring round.
- Nobody can be booked past the limit, organisers included: raise `places`
  instead. Lowering `places` removes nobody.
- Once a trip starts or is cancelled, neither it nor its bookings can change.

## API for the screens

`CONTRACT.md` lists the main calls. All except `/health` and the two login calls
need `Authorization: Bearer <session>`. Refusals are `{"error": "..."}`, worded
so that they can be shown to the person.

Also available:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `{"guest_name"}` books with a guest, or adds one later. |
| `POST /trips/{id}/remove-guest` | member | The member keeps their place or turn. |
| `POST /trips/{id}/accept` | member | Take a free place in the last 24 hours. |
| `POST /logout`, `POST /logout/everywhere` | member | |
| `GET /members` | organiser | Includes removed members (`active: false`). |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser`. |
| `POST /members/{id}/logout` | organiser | For a lost phone. |
| `GET /log` | organiser | Who did what, and when. |
| `GET /mail/failures` | organiser | Mail that could not be sent. |
| `GET /export` | organiser | All the club's records as one file. |

- Organisers may add `"member_id"` to signup, remove-guest, dropout and accept.
- `PATCH /trips/{id}` also takes `contacts`, a list of organisers' member ids.
- `POST /trips/{id}/cancel` takes an optional `reason`.
- `GET /trips` shows upcoming trips; add `?past=true` for all.
- Trips include `cancelled`, `my_status`, `position` and `starts_at_local`.
- Members with a place see `going` as a list of names such as `"Mary O. + guest"`.

## If the organisers are gone

Set `ORGANISER_EMAIL` to a new address and restart: that person is added, or
switched back on, as an organiser. This happens when the value differs from the
one last used (or there is no organiser at all), so an organiser who has been
removed does not come back just because the server restarted.

## Moving to another computer

1. An organiser saves `GET /export` to a file.
2. Copy that file, `config.json` (into the new `DATA_DIR`) and `templates/`.
3. Start the new server with `IMPORT_FILE` pointing at the file.

People log in again there. Stop the old server once the export is taken, or
both may send the same reminders. The export holds names and phone numbers, so
treat it with care and delete it afterwards.

## Using a real mail service

Write a class that is created with the data folder and has `send(message)`, where
`message` has `id`, `to`, `subject`, `body`, `kind` and sometimes `reply_to` (a
list). Raise an exception if it cannot be sent, and give network calls a time
limit. Then set `MAIL_SENDER=your_module:YourClass`. Nothing else changes.

## For developers

| File in `club/` | What it holds |
|---|---|
| `web.py` | Routes and permissions |
| `bookings.py` | Sign-up, waiting list and reminder rules |
| `trips.py`, `members.py`, `auth.py` | Trips, members, logging in |
| `notices.py`, `mail.py`, `wording.py` | Who is emailed, delivery, text |
| `app.py` | Start-up and the background worker |
| `db.py`, `settings.py`, `clock.py` | Storage, settings, time |
| `portability.py`, `history.py` | Export and import, the log |

Tests start real servers on local ports: `python3 -m unittest discover -s tests`.
If `DATA_DIR/now.txt` holds a time such as `2027-05-01T08:00:00Z`, the server
takes that as the current time.
