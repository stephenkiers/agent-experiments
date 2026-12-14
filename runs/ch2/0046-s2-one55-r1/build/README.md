# Walking club trips: back end

Members sign up for trips with limited places, drop out, and queue when a trip is
full. Organisers manage members and trips. Python 3.9+, standard library only
(the time zone data comes from the operating system).

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

    python3 -m unittest discover tests

It listens on 127.0.0.1 only and speaks plain HTTP: put a web server with HTTPS
in front of it. It writes mail to `DATA_DIR/outbox/` as JSON files; something
else has to send them, using `to`, `reply_to`, `subject` and `body`. Back up
`DATA_DIR`. It contains login links and members' phone numbers, so keep it private.

## Settings: `DATA_DIR/config.json`

Read at start-up (restart after editing). Every key is optional.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Used for times in mail and for the reminder hour |
| `reminder_days` | 2 | Days before the trip the reminder goes |
| `reminder_hour` | 9 | Hour of day, club time |
| `late_window_hours` | 24 | Within this of the start, freed places are offered, not assigned |
| `club_name` | `Walking Club` | Signature on emails |
| `club_contact` | `ORGANISER_EMAIL` | Reply address when a trip has no contacts, and for login mail |

## API

`CONTRACT.md` lists the basic calls. These are the additions for the screens.

| Call | Who | Notes |
|---|---|---|
| `POST /trips/{id}/signup` | member | Optional `guest_name`; repeat with it to add a guest later |
| `POST /trips/{id}/dropout` | member | Optional `"guest_only": true` removes just the guest |
| `POST /trips/{id}/accept` | member | Take a place offered in the late window |
| (the three above) | organiser | Optional `member_id` to act for someone who phoned |
| `GET /trips?past=true` | anyone logged in | Include trips that have started |
| `GET /members` | organiser | Current members, with ids |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `email`, `organiser`; members may change their own name and phone |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Optional `details` (meeting point and so on) and `contacts` (member ids) |

A trip also carries `starts_at_local`, `cancelled`, `details`, `contacts` and
`me` (`status` is `going`, `waiting`, `offered` or `none`). `starts_at` is UTC; a
time sent without an offset is read as club time.

## How it behaves

Decisions the club has made are in `ANSWERS.md`. Where the club left it open,
these are the choices made here. **The committee should check them.**

**Places**
- Members can drop out until the trip starts. In the late window the trip's
  contacts are emailed about it.
- While a freed place is on offer, newcomers join the waiting list. If nobody
  holding an offer is left who could use it, it is offered to them.
- A waiting pair needs two free places to accept; they cannot split.
- Organisers cannot go over the limit or jump the queue. To fit someone in,
  raise `places` (the waiting list is served first).
- Organisers who go on a trip sign up and take a place like anyone else.
- No limit on rejoining or on the number of trips, and overlapping trips are allowed.
- Sign-ups open as soon as a trip is created.

**Trips**
- Once a trip starts it is frozen and counts as past, even if it lasts several days.
- Cancelling is final. Make a new trip instead.
- A change of title or time emails everyone going or waiting, who keep their
  places. A change of date sends the reminder again. A change in the number of
  places emails only those it moves up.
- The contact for a new trip is whoever created it.
- Guests' names are shown to organisers only.

**Members and mail**
- Actions such as signing up and dropping out are confirmed by email, at any hour.
- There is no "you didn't get a place" email, and organisers are only emailed
  about late drop-outs from trips they are contacts for.
- Rejoining with the same email restores the old record.
- Organisers can promote, demote and remove each other, as long as one remains.
- Phone numbers are kept indefinitely.

## Not built

Bulk import (the 200 existing members can be added by a script calling
`POST /members`), attendance records, a sign-up history, payments, and clearing
out old login tokens and sent mail from the database.

## Layout

    club/api.py        routes and permissions
    club/bookings.py   places, waiting list, offers
    club/trips.py      trips and who sees what
    club/members.py    members, login, sessions
    club/reminders.py  the reminder
    club/notices.py    wording of every email
    club/mail.py       outbox
    club/app.py        transactions and the background timer
    club/store.py      database tables
    club/settings.py   configuration and clock
