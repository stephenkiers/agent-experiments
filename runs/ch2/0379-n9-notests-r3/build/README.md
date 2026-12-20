# Walking club trips

Back end for trip sign-ups: places, waiting lists, login links and emails.
Python 3 (3.9 or later), standard library only.

```sh
DATA_DIR=./data PORT=8000 ORGANISER_EMAIL=you@example.org python3 server.py
```

`ORGANISER_EMAIL` is only used on the very first start, to create the first organiser.

## Settings: `DATA_DIR/config.json`

Created on first start. Restart after changing it. A mistake stops the server with a message.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | the club's time zone, used in emails and for reminders |
| `club_contact` | empty (first organiser) | where replies go when a trip has no contacts |
| `late_window_hours` | 24 | free places are offered, not handed out, this close to a trip |
| `reminder_days`, `reminder_hour` | 2, 9 | when the reminder goes, in club time |
| `signup_closes_hours` | 0 | no new sign-ups or added guests this close to a trip, organisers included; 0 means open until the start |
| `guest_limit` | 1 | guests per member per trip (0 or 1) |
| `login_link_days`, `session_days` | 7, 90 | how long links and logins last |
| `login_links_per_hour` | 3 | per email address |
| `mail_retry_minutes`, `mail_retry_hours` | 5, 24 | retrying failed mail |

## Email wording

Edit the files in `templates/`. The first line is `Subject: ...`, then a blank line, then the
text. Words in `{braces}` are filled in; use only the ones already in that file (the full list
per kind is in `club/mail.py`). Changes apply to the next email. If an edit breaks a file, the
original wording (`club/originals/`) is sent and the problem is written to `server.log`.

## Sending real email

By default each email is written to `DATA_DIR/outbox/`. To use a mail service, write a Python
module with `send(message)` and set `MAIL_SENDER` to its name. `message` is a dict with `to`,
`subject`, `body`, `kind` and `reply_to` (a list; use it as the Reply-To header). `send` should
raise an exception if it fails, and should use a network timeout. A crash in the middle of
sending can repeat that one email.

## API

JSON in and out. All but health and login need `Authorization: Bearer <session>`.
Refusals are `{"error": "code", "message": "A sentence."}`. Times are UTC.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout`, `POST /logout/all` | member | |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}`, `DELETE /members/{id}` | organiser | any of the above |
| `GET /trips` (`?past=true`), `GET /trips/{id}` | member | |
| `GET /me/trips` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places`, `meeting_point` and `reserve_limit` (optional) |
| `PATCH /trips/{id}` | organiser | any of those, or `contacts` (organiser ids) |
| `POST /trips/{id}/cancel`, `.../reopen` | organiser | |
| `POST /trips/{id}/copy` | organiser | `starts_at` |
| `POST /trips/{id}/signup` | member | `guest_name` (optional) |
| `POST /trips/{id}/dropout`, `.../accept`, `DELETE .../guest` | member | |
| `GET /log`, `GET /mail/failures` | organiser | |
| `GET /stats` | organiser | |

`GET /me/trips` lists the trips the caller is booked on that have not started and are not
cancelled, soonest first: `{"trips": [...]}`, each with `id`, `title`, `starts_at`,
`meeting_point` and `status` (`going`, `waiting` or `offered`). Unless `going`, it also has
`position`, the caller's place in the waiting list, counted from 1.

`GET /stats` gives the committee's numbers: `members` (removed ones not counted), then for trips that
have not started and are not cancelled, `upcoming_trips`, `places`, `places_taken` (guests
included) and `waiting` (bookings, so a member waiting with a guest counts once).

Reopening puts a cancelled trip back on with everyone booked as before (except members removed
since), and emails them. It is refused with 409 once the start time has passed.

A trip's `meeting_point` is one line of up to 200 characters; `""` means none. Changing it
sends no email.

A trip's `reserve_limit` is the most bookings its waiting list may hold: 0 to 100000, or `null`
(the default) for no limit. 0 means no waiting list. A sign-up that would have to wait when the list
is full is refused with 409. Lowering the limit removes nobody, and changing it sends no email.

Copying makes a new trip with the same title, places, meeting point, waiting list limit and contacts, at the new
start time, with nobody booked on it. Past and cancelled trips can be copied.

Organisers can add `member_id` to sign-up, drop-out, accept and guest removal to act for
someone else. A trip's `me.status` is `going`, `waiting`, `offered` (a place is free for the
first to accept) or `none`.

## Looking after it

Everything is in `DATA_DIR` (`club.db` is the data). The service makes no backups, so copy that
folder regularly. Errors go to `DATA_DIR/server.log`. Nobody is told if the server stops.

The code is in `club/`; the booking rules are all in `club/bookings.py`.
