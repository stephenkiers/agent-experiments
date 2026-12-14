# Walking club trips

The back end for trip sign-ups and waiting lists. Python 3.9+, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.
`ORGANISER_EMAIL` creates the first organiser on the first start. Everything is
kept in `DATA_DIR`: `club.db` (back this up), `config.json` and `outbox/`.

**Mail is not sent by this program.** Each email is written as a JSON file in
`outbox/`. Something else has to send and then remove them. Login links point at
`https://club.example/login`, so change that in `club/auth.py` once the screens have
a real address.

## Settings (`DATA_DIR/config.json`, read at startup)

All are optional. An unknown or badly typed setting stops the server with a message.

| Setting | Default | Meaning |
|---|---|---|
| `club_name` | `"Walking Club"` | Used in emails |
| `timezone` | `"Europe/London"` | Times in emails and the reminder hour |
| `club_contact` | first organiser | Gets organiser mail for a trip with no contacts |
| `late_window_hours` | 24 | Before the start: no automatic moving up, places are offered |
| `claim_hours` | 24 | How long an offer can be accepted after the latest email about it |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, club time |
| `empty_place_alert_hours` | 6 | When contacts are told about empty places |
| `guest_limit` | 1 | Guests per member per trip (0 means none) |

`claim_hours`: the committee asked for this number but its meaning was never
spelled out, so **please confirm it**. With the defaults it changes nothing, because
an offer made in the last 24 hours lasts until the trip starts. If set lower, an
unaccepted offer lapses and stops holding back new sign-ups. It is renewed when
another place frees up.

## Calls

JSON in and out. After logging in, send `Authorization: Bearer <session>`.
Refusals are 4xx with `{"error": "plain English"}`.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | 3 links per address per hour; the reply never varies |
| `POST /login` `{token}` | anyone | Link lasts 7 days, session 90 |
| `GET /members` | organiser | Current members, with ids |
| `POST /members` `{email, name, phone, organiser}` | organiser | |
| `DELETE /members/{id}` | organiser | Switches off; history is kept |
| `GET /trips`, `GET /trips?past=true` | logged in | Started trips only with `past=true` |
| `GET /trips/{id}` | logged in | What you see depends on who you are |
| `POST /trips` `{title, starts_at, places}` | organiser | |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` (whole list of ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `guest_name` (`""` removes), or `guest_names` if the limit is over 1 |
| `POST /trips/{id}/dropout` | member | Safe to repeat |
| `POST /trips/{id}/accept` | member | Take an offered place; safe to repeat |

Organisers can add `member_id` to the last three to act for someone.

Every trip also carries `cancelled`, `my_status` (`going`, `waiting`, `none`),
`my_guests` and, when waiting, `my_position`. Members with a place get `going` as
`[{"name": "Mary O."}]`, guests included. Organisers get full `going` and `waiting`
lists with phones and guest names, and `contacts`.

## Code

| File | What is in it |
|---|---|
| `club/bookings.py` | Sign-up, waiting list and offer rules. Start here. |
| `club/scheduled.py` | Reminders and empty-place alerts |
| `club/notices.py` | Wording of emails about trips |
| `club/trips.py`, `members.py`, `auth.py` | Trips, members, login |
| `club/web.py` | Routes and permissions |
| `club/app.py`, `db.py`, `mail.py`, `clock.py`, `config.py` | Plumbing |

Each request is one database transaction, handled one at a time, so two people
cannot take the same place. Mail is queued in the same transaction.

## Tests

    python3 -m unittest discover tests

They start real servers on local ports. Writing a time to `DATA_DIR/now.txt`
moves the server's clock.
