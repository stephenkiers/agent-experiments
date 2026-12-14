# Walking club trips

The back end for signing up to trips: places, guests, waiting lists, emails and reminders.
Python 3.9 or later, standard library only.

```
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests        # needs to open local ports
```

It listens on 127.0.0.1 only; put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` is used on the first start only.

## The rules

- A place is one person. A member may bring a guest, who takes a place; both wait together.
- The waiting list is first come, first served. Someone with a guest is passed over while there is
  room for only one, and keeps their turn.
- **Last 24 hours:** nobody is moved up automatically. Everyone waiting is emailed and the first to
  accept gets the place (without their guest if there is room for one only). Anyone else may also
  sign up and take it. The trip's contacts are told about late drop-outs.
- Sign-ups and drop-outs stop when the trip starts; so do edits and cancelling.
- Reducing places never removes anyone; the trip is just over-full.
- One reminder, two days before at 09:00 club time, or at once if a place is got later.
- Removing a member switches them off and frees their future places. Their history is kept.
  Adding the same address again switches them back on.

## Settings: `DATA_DIR/config.json`

Created on the first start. **Restart after changing it.**

| Setting | Standard | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder |
| `late_window_hours` | 24 | When freed places stop being handed out automatically |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `max_guests` | 1 | Guests per member per trip |
| `login_link_days` | 7 | How long a login link works |
| `login_links_per_hour` | 3 | Per email address |
| `session_days` | 90 | How long someone stays logged in |
| `mail_retry_hours` | 24 | How long to keep trying to send an email |
| `club_contact` | first organiser | Replies go here if a trip has no contacts |
| `mail_sender` | `outbox` | Or the `MAIL_SENDER` environment variable |
| `auth` | `link` | Or the `AUTH` environment variable; `header` trusts `X-Member-Email` |

With `AUTH=header`, whatever sits in front **must strip any `X-Member-Email` sent by the public**,
and nothing untrusted may reach the port directly; otherwise anyone can be anyone.

Email wording is in [`templates/`](templates/README.md). To use a real mail service, see
`club/senders.py`.

## API, beyond `CONTRACT.md`

Bodies and replies are JSON. Refusals are 4xx with `{"error": "..."}`.
Times are UTC; `starts_at_local` is the club-time wording.

| Call | Who | Notes |
|---|---|---|
| `GET /me`, `POST /logout`, `POST /logout/all` | member | `all` also cancels unused login links |
| `GET /members` (`?removed=true`) | organiser | |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser` |
| `POST /members/{id}/logout` | organiser | For a lost phone |
| `GET /trips?past=true` | member | Includes past trips |
| `PATCH /trips/{id}` | organiser | Also `contacts`: a list of organisers' ids |
| `POST /trips/{id}/signup` | member | `guest_name`; `""` removes the guest, leaving it out changes nothing. `guest_names` if `max_guests` > 1 |
| `POST /trips/{id}/accept` | member | Take a late free place |
| signup, dropout, accept with `member_id` | organiser | On a member's behalf; they are emailed |
| `GET /log` (`?trip_id=`, `?member_id=`) | organiser | Who did what, and when |
| `GET /mail/failures` | organiser | Mail not delivered |
| `GET /export` | organiser | Everything, as one JSON file. Contains phone numbers |

A trip includes `cancelled` and `you` (your own status). Members with a place also get `going`, a
list such as `["Mary O.", "Tom B. + guest"]`.

## Looking after it

- Everything is in `DATA_DIR`. The service makes **no backups** and alerts nobody if it stops;
  errors are printed to the screen. To back up, stop it and copy the folder.
- **Moving machine:** save `GET /export`, then start the new server with an empty `DATA_DIR` and
  `IMPORT_FILE=/path/to/export.json`. Everyone will need a new login link.

## The code

`club/bookings.py` holds the rules about places; start there. `settle()` in it does all the timed
work and can safely be run at any time. `api.py` is the routes, `mail.py` the email queue,
`auth.py` how people are identified, `records.py` the log and export.
