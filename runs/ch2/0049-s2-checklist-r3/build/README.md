# Walking club trips

The back end for signing up to club trips. Python 3.11 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest        # end-to-end tests
```

`ORGANISER_EMAIL` is only used on the very first start, to create the first organiser.
Their name is taken from the address; change it with `PATCH /members/{id}`.

The server listens on 127.0.0.1 only. To put it on the internet, run it behind a web
server that provides HTTPS and limits how often `/login/request` can be called.

## Settings

Optional `DATA_DIR/config.json`, read at start (restart after editing). All keys are optional.

| Key | Default | Meaning |
|---|---|---|
| `late_window_hours` | 24 | This close to a trip, nobody is moved off the waiting list automatically |
| `reminder_days` | 2 | How many days before a trip the reminder goes |
| `reminder_hour` | 9 | The hour it goes, in club time (0–23) |
| `timezone` | `Europe/London` | Used for every time in emails, and for times sent without an offset |

## Email

The server does not send mail. Each message is written to `DATA_DIR/outbox/` as JSON with
`to`, `subject`, `body`, `kind`, and for trip mail `reply_to` (the trip's contacts).
**Whatever sends these must honour `reply_to`**, and should delete or move files once sent.
Login emails contain working login links, so keep `DATA_DIR` private.

## Data and backups

Everything is in `DATA_DIR/club.db` (SQLite). Back it up with
`sqlite3 club.db ".backup copy.db"`, or copy it while the server is stopped.

## API

JSON in and out. Refusals are 4xx with `{"error": "..."}`, worded so a screen can show it.
Everything except `/health` and the two login calls needs `Authorization: Bearer <session>`.
Login links last 7 days and can be reused; sessions last 90 days.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | Same reply for non-members |
| `POST /login` `{token}` | anyone | Returns `session`, `member_id`, `organiser` |
| `GET /members` | organiser | Includes people who have left (`active: false`) |
| `POST /members` `{email, name, phone, organiser}` | organiser | Using a leaver's email brings them back |
| `PATCH /members/{id}` | organiser, or self | Members may change only their `name` and `phone` |
| `DELETE /members/{id}` | organiser | Switches them off; history is kept |
| `GET /trips` | member | Add `?include_past=true` for trips that have started |
| `POST /trips` `{title, starts_at, places, contacts?}` | organiser | `contacts` defaults to you |
| `GET /trips/{id}` | member | What you see depends on who you are |
| `PATCH /trips/{id}` | organiser | `title`, `starts_at`, `places`, `contacts` |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` `{guest_name?}` | member | Repeat with `guest_name` to add a guest |
| `POST /trips/{id}/dropout` `{guest?}` | member | `{"guest": true}` removes just the guest |
| `POST /trips/{id}/accept` | member | Take a late free place |

Organisers can add `member_id` to `signup`, `dropout` and `accept` to act for someone.

Trips also carry `starts_at_local`, `cancelled`, `contacts`, `contact_names`, `my_status`,
and where relevant `my_guest_name` and `my_position`. `going` for a member is a list of
`{name}` (first name and initial, guests included). For organisers, a guest appears as
`guest_name` on the member's entry.

## How booking works

- A guest takes a place. A member and guest are never split: if one place is free they keep
  their turn and the next person needing one place gets it.
- Until the late window, free places go to the waiting list automatically. Inside it,
  everyone waiting is emailed and the first to accept gets the place.
- Nothing about bookings can change once a trip has started.
- Cutting a trip's places removes nobody; it just stays over-full.
- A reminder goes once to each person with a place (straight away if they get the place
  late), and again if the trip's time changes.

## Choices made that the club may want to change

These were left open; say if any are wrong.

- Members can drop out right up to the start. A drop-out inside the late window emails the
  trip's contacts. Organisers get no other alerts.
- In the late window a free place is kept for people already waiting. Someone signing up
  after it came free joins the list and can't accept it, unless those ahead all leave.
- Organisers acting for a member follow the same limits and waiting-list order.
- Organisers who walk take a place like anyone else.
- Members are emailed to confirm their own sign-ups and drop-outs.
- A new title or time emails everyone signed up or waiting; a change of places does not.
- A guest can't be added when the trip is full, even by someone on the waiting list.
- Cancelled trips can't be reinstated; create a new one.

## Not built

Bulk import of members, per-trip sign-up deadlines, extra trip details (meeting point,
description, difficulty), membership payment checks, limits on bookings per person,
blocking overlapping trips, and automatic deletion of old data.

## Code

| File | Holds |
|---|---|
| `club/bookings.py` | Sign-up, drop-out and waiting-list rules |
| `club/trips.py`, `club/members.py`, `club/auth.py` | The rest of the operations |
| `club/reminders.py`, `club/mail.py` | When reminders go; the wording of every email |
| `club/web.py` | Routes and who may call them |
| `club/app.py`, `club/db.py` | Transactions, the timer, the schema |
