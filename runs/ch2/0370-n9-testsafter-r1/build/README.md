# Walking club trips

The back end for trip sign-ups and waiting lists. Python 3 (tested with 3.14), standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests
```

`ORGANISER_EMAIL` is only used while the club has no organiser (normally the first start).

## Running it

| Setting (environment) | Meaning |
|---|---|
| `PORT`, `DATA_DIR` | Where to listen (127.0.0.1 only) and where everything is kept. |
| `MAIL_SENDER` | Name of an importable module with `send(message)`. Unset: emails are written to `DATA_DIR/outbox/`. |

- It listens on this machine only. Put it behind a web server that does HTTPS.
- **Login links** are written as `https://club.example/login?token=...`; change `LINK` in
  `club/auth.py` when the screens have a real address.
- **Errors** go to `DATA_DIR/errors.log`. Nothing tells anyone if the service stops.
- **Backups:** it makes none. Copy `DATA_DIR` daily. With the server running, copy `club.db`
  together with `club.db-wal`, or use `sqlite3 club.db ".backup copy.db"`. Restoring an older
  copy loses later changes and may send some emails again.
- **Existing members:** `DATA_DIR=./data python3 import_members.py members.csv`
  (header `name,email,phone`; addresses already present are skipped; no emails are sent).

### A real mail service

`send(message)` receives `to`, `subject`, `body`, `kind`, `reply_to` (a list) and `id`. Raise an
exception if it couldn't be sent; it is retried for 24 hours and listed at `GET /mail/failures`.
Give your network calls a timeout: one send that never returns holds up all the mail after it.
After a crash a message may be passed in twice with the same `id`.

## For the committee and the secretary

Changes take effect without a restart.

`DATA_DIR/config.json` (created on first start):

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | Before this, free places are given out automatically; after it, first to accept. |
| `claim_hours` | 24 | How long someone with a guest has to accept a single place. |
| `signup_closes_hours` | 0 | Sign-ups and new guests are refused less than this many hours before the start, organisers' too. 0: open until the start. Dropping out and accepting still work. |
| `reminder_days`, `reminder_hour` | 2, 9 | When reminders go, in club time. |
| `timezone` | `Europe/London` | Club time. |
| `club_contact` | `""` | Replies go here when a trip has no contact. |

A mistake stops the server from starting. A mistake made while it runs is noted in
`errors.log` and the previous settings stay in use.

**Email wording** is in `templates/`: a `Subject:` line, a blank line, then the message.
Words in `{braces}` are filled in: `{member_name}`, `{trip_title}`, `{trip_time}`,
`{description}`, `{guest_name}`, `{position}`, `{deadline}`, `{reason}`, `{link}`. Not every
email has all of them. A line whose braces are all empty (no guest, say) is left out. If a
file is broken, the original wording (`club/default_templates/`) is sent and `errors.log` says why.

## For whoever builds the screens

`CONTRACT.md` describes the main calls. Also available:

| Call | Who | Notes |
|---|---|---|
| `POST /logout`, `POST /logout/all` | logged in | This device, or everywhere. |
| `GET /members`, `PATCH /members/{id}` | organiser | Any of `email`, `name`, `phone`, `organiser`. Removed members answer 404 to `PATCH`. |
| `POST /members/{id}/erase` | organiser | Removes a person's details for good. |
| `POST /trips/{id}/accept` | member | Take an offered or late free place. |
| `DELETE /trips/{id}/guest` | member | Remove only the guest. |
| `GET /trips?past=true` | logged in | Include past trips. |
| `GET /me/trips` | logged in | The caller's own bookings on trips not yet started or cancelled, soonest first. |
| `GET /stats` | organiser | A few numbers for the committee. |
| `GET /log`, `GET /mail/failures` | organiser | History, and unsent email. |

- `GET /stats` replies with `members` (not counting removed ones; organisers are members) and, over trips
  not yet started or cancelled, `upcoming_trips`, `places`, `places_taken` (guests included) and `waiting`
  (bookings, so a member with a guest is one; those holding an offer are still waiting).
- `GET /me/trips` replies `{"trips": [...]}`, each with `id`, `title`, `starts_at`, `meeting_point` and
  `status` (`going`, `waiting` or `offered`). Unless `going`, it also has `position` in the waiting list.
- `POST /trips/{id}/copy` (organisers), body `{"starts_at": ...}`, sets up a new trip like that one and
  replies 201 `{"id": ...}`. Title, description, places, waiting list limit, meeting point and contacts are copied;
  bookings and cancellation are not. Past and cancelled trips can be copied. It sends no email.
- `POST /trips/{id}/reopen` (organisers) puts a cancelled trip back on and replies 200 with the trip.
  Bookings and their order are kept, and everyone booked gets a `reopened` email. People who have left
  the club lose their places. A trip that isn't cancelled is left alone; one whose start time has passed
  gets 409.
- Organisers act for a member by adding `{"member_id": ...}` to sign-up, drop-out, accept or guest removal.
- Trips take an optional `reserve_limit`: the most bookings (a member with a guest is one) that may wait,
  0 for no waiting list, `null` (the default) for no limit. A sign-up, organisers' too, that would wait
  beyond it gets 409. Lowering it removes nobody.
- Sign-up takes an optional `guest_name`; trips take `description` and `contacts`; cancelling takes `reason`.
- Trips take an optional `meeting_point` (one line, up to 200 characters; `""` clears it). Changing it
  sends no email, and it isn't included in any email.
- Every trip has `me`: `status` (`going`, `waiting`, `offered`, `none`), `position`,
  `guest_name`, `offer_expires_at`, `can_accept`. An offered booking's sign-up reply still says `waiting`.
- Refusals are `{"message": "..."}`, written to be shown to members as they are.

## Where things are

| File in `club/` | What it does |
|---|---|
| `bookings.py` | **The waiting-list rules**, reminders and timed work. Start here. |
| `trips.py`, `members.py`, `auth.py` | Trips, members, logging in. |
| `web.py` | Routes and permissions. |
| `stats.py` | The committee's numbers. |
| `mail.py`, `templates.py` | Email queue, sending and wording. |
| `db.py`, `settings.py`, `times.py` | Storage, `config.json`, the clock. |

One lock and one database transaction cover each request, so two people can't take the same
place. That is plenty for a club of 200.
