# Walking club trip sign-ups

The back end for members to sign up to trips, drop out and join waiting lists.
Python 3.9 or later, standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

`ORGANISER_EMAIL` is only used the very first time, to create the first organiser.
The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.

**Looking after it:** back up the `DATA_DIR` folder (restoring an old copy loses
later sign-ups and may resend some emails). Errors go to `DATA_DIR/server.log`;
nothing alerts anyone, so someone should look now and then. Organisers can see
undelivered email at `GET /mail/failures`.

## Settings: `DATA_DIR/config.json`

Written with the defaults on first start. Restart after changing it.

| Setting | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | This close to a trip, freed places are offered, not given |
| `reminder_days`, `reminder_hour` | 2, 9 | When reminders go (club time) |
| `guests_per_member` | 1 | Guests one member may bring on a trip |
| `login_link_days` | 7 | How long a login link works |
| `session_days` | 90 | How long someone stays logged in |
| `login_links_per_hour` | 3 | Per email address |
| `timezone` | `Europe/London` | For everything shown and sent |
| `club_contact` | none | Replies for trips with no contacts (else the longest-standing organiser) |
| `mail_sender` | `outbox` | How mail is sent; the `MAIL_SENDER` environment variable overrides it |

Email wording is in `templates/`, one file per kind plus `phrases.txt`. The first
line is the subject; words starting with `$` are filled in. Changes apply to the
next email, with no restart.

To use a real mail service, write a function and set `MAIL_SENDER=module:function`;
see the top of `club/mail.py`.

## API

`CONTRACT.md` lists the main calls. Every refusal is `{"error": "message"}`, fit to
show to the person. In addition to the contract:

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | `guest_name` adds or renames a guest; `null` or `""` removes them. `guest_names` (a list) if more than one is allowed |
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| `member_id` on signup, dropout, accept | organiser | Act for that member |
| `"over_limit": true` on signup | organiser | Give a place even if the trip is full |
| `contacts` on `POST`/`PATCH /trips` | organiser | List of organiser ids |
| `GET /trips?past=true` | member | Include past trips |
| `GET /members` | organiser | All members, including removed ones |
| `GET /log` | organiser | Who did what, and when |
| `GET /mail/failures` | organiser | Email that has not got through |
| `POST /logout`, `POST /logout/everywhere` | member | The second also cancels login links |

Trips also carry `cancelled`, `starts_at_local`, `my_status`, and if booked
`my_guests` (and `my_position` when waiting).

## Code

| File | What is in it |
|---|---|
| `club/trips.py` | Trips, places, waiting list, reminders: the club's rules |
| `club/members.py` | Members and logging in |
| `club/mail.py` | Templates, the mail queue and retries |
| `club/app.py` | Routes, permissions, timed work |
| `club/web.py` | The HTTP server |

## Tests

    python3 -m unittest discover -s tests

They call the application directly, without opening a network port.
