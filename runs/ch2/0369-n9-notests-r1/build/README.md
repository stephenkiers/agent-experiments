# Walking club trip sign-ups

The back end only: a JSON-over-HTTP service that screens can be built on.
Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only. To put it on the internet, run it behind a web
server that provides HTTPS.

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on |
| `DATA_DIR` | Folder for everything the service saves |
| `ORGANISER_EMAIL` | The first organiser (used only while there is no organiser) |
| `MAIL_SENDER` | Python module with `send(message)`; unset writes to `DATA_DIR/outbox/` (see `club/outbox.py`) |

## Settings: `DATA_DIR/config.json`

All are optional. Changes apply without a restart. A mistake stops the service
from starting; one made while it runs is noted in `errors.log` and ignored.

```json
{
  "late_window_hours": 24,
  "claim_hours": 24,
  "reminder_days": 2,
  "reminder_hour": 9,
  "timezone": "Europe/London",
  "club_contact": "",
  "signup_closes_hours": 0
}
```

`signup_closes_hours` closes sign-ups that many hours before a trip starts; `0`
leaves them open until the start. Once closed, nobody can sign up, join the
waiting list or add a guest, including an organiser acting for a member.
Dropping out, removing a guest and accepting an offered place still work, and
places still go to the waiting list as below.

## Email wording

Edit the files in `templates/`: a `Subject:` line, a blank line, then the
message. Words in `{braces}` are filled in: `{member_name}`, `{trip_title}`,
`{trip_time}`, `{description}`, `{guest_name}`, and in their own emails
`{position}` (waiting list), `{deadline}` (offer), `{reason}` (cancellation)
and `{link}` (sign-in, where it is required). If a file is broken, the original
wording (`club/original_templates/`, leave those alone) is sent instead.

## How places are given out

* The waiting list is first come, first served; free places go automatically.
* A member with a guest needs two places. While only one is free, the next
  person who needs one gets it. If only members with guests are waiting, each
  in turn has `claim_hours` to take it without the guest.
* Within `late_window_hours` of the start, nothing is automatic: those waiting
  are emailed and the first to accept gets the place.
* Reducing the places removes nobody; the trip is simply over-full.

## Endpoints

Send `Authorization: Bearer <session>` on everything except `/health`,
`/login/request` and `/login`. A refusal has a 4xx status and
`{"message": "..."}`, fit to show to a member.

| Call | Who | Body |
|---|---|---|
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `POST /logout`, `POST /logout/all` | logged in | |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | any of the above |
| `DELETE /members/{id}` | organiser | |
| `POST /members/{id}/erase` | organiser | |
| `GET /trips` (`?past=true` for all), `GET /trips/{id}` | logged in | |
| `GET /me/trips` (your upcoming bookings) | logged in | |
| `POST /trips` | organiser | `title`, `starts_at`, `places`, `description`, `meeting_point`, `reserve_limit` |
| `PATCH /trips/{id}` | organiser | any of the above, `contacts` (organiser ids) |
| `POST /trips/{id}/cancel` | organiser | `reason` (optional) |
| `POST /trips/{id}/reopen` | organiser | |
| `POST /trips/{id}/copy` | organiser | `starts_at` |
| `POST /trips/{id}/signup` | logged in | `guest_name` (optional) |
| `POST /trips/{id}/dropout`, `POST /trips/{id}/accept` | logged in | |
| `DELETE /trips/{id}/guest` | logged in | |
| `GET /stats` (numbers for the committee) | organiser | |
| `GET /log` | organiser | |
| `GET /mail/failures` | organiser | |

`PATCH /members/{id}` corrects a member's details; a removed member answers 404.
Changing the email address cancels any sign-in links not yet used.

For the four booking calls, an organiser may add `member_id` to act for someone.

A trip's `meeting_point` is optional: one line of up to 200 characters, `""`
when none is set. Send `""` to clear it.

A trip's `reserve_limit` is the most bookings its waiting list takes (a member
with a guest is one booking): a whole number, 0 for no waiting list, or `null`
(the default) for no limit. A sign-up that would have to wait on a full list is
refused. Lowering the limit removes nobody.

Reopening puts a cancelled trip back on, as long as its start time has not
passed. Everyone booked keeps their place or spot in the queue and is emailed
(`reopened`); anyone removed from the club in the meantime is left off. Any
place then free goes to the waiting list as usual. Reopening a trip that isn't
cancelled does nothing.

Copying a trip makes a new one with the same title, description, places,
meeting point, waiting list limit and contacts, at the new start time, with nobody booked on it.
A cancelled or past trip can be copied too.

In a trip, `me` is the caller's own position (`status` is `going`, `waiting`,
`offered` or `none`). Organisers also get `going`, `waiting` and
`waiting_count`; a member with a place gets `going` as short names.

## Loading the existing member list

Save the spreadsheet as CSV with the header `name,email,phone`, then:

    DATA_DIR=./data python3 import_members.py members.csv

## Looking after it

* **Back up** by copying `DATA_DIR` daily. Restoring yesterday's copy loses
  recent changes and may send some emails again.
* **Errors** go to `DATA_DIR/errors.log`. Nobody is told if the service stops,
  so set the machine to restart it.
* **Unsent mail** is retried for 24 hours, then stays at `GET /mail/failures`.
* **Erasing a member** clears the database. Emails already written to
  `outbox/`, old backups and free text typed into trips are not altered.

## The code

`server.py` starts things. In `club/`: `web.py` (HTTP), `api.py` (endpoints),
`fields.py` (input checks), `places.py` (who gets a place, reminders),
`bookings.py`, `trips.py`, `members.py`, `auth.py`, `notices.py` and
`wording.py` (composing mail), `mail.py` and `outbox.py` (sending), `db.py`,
`context.py`, `clock.py`, `config.py`.
