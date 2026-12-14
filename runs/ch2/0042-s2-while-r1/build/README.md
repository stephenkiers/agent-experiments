# Club trips

Back end for the walking club's trips: sign-ups, waiting lists and emails.
Python 3.9+, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

The server listens on 127.0.0.1 only; put a web server with HTTPS in front of it.
Mail is not sent: each message is written to `DATA_DIR/outbox/` as JSON
(`to`, `kind`, `subject`, `body`, and `reply_to` for trip mail) for something
else to deliver. Everything else is in `DATA_DIR/club.db`; back that up.

## Settings (`config.json`, read at start-up)

| Name | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | times in emails, and `reminder_hour` |
| `late_window_hours` | 24 | this close to the start, freed places are offered, not given |
| `reminder_days`, `reminder_hour` | 2, 9 | when reminders go |
| `site_url` | `https://club.example` | base of links in emails |

## API

`CONTRACT.md` lists the core calls. Also:

| Call | Who | Notes |
|---|---|---|
| `GET /members` | organiser | `{"members": [...]}` |
| `PATCH /members/{id}` | organiser | any of `name`, `phone`, `email`, `organiser` |
| `GET /trips?past=true` | member | includes trips already started |
| `POST /trips/{id}/signup` | member | optional `guest_name`; repeat to add or rename a guest |
| `POST /trips/{id}/accept` | member | take a free place while waiting |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` removes just the guest |

Organisers may add `member_id` to signup, accept and dropout to act for someone.
Trips also take `meeting_point`, `description` and `contacts` (organiser member
ids), and report `cancelled`, `my_status`, `my_position` and `my_guest_name`.

The first organiser is created with the name "Organiser" and no phone number;
set them with `PATCH /members/{id}`.

## Rules

From the club:
- One member per email address (ignoring case and spaces); one guest per trip.
  Member and guest get places together or not at all.
- Freed places go to the first waiting booking that fits, except in the late
  window, when everyone waiting is emailed and the first to accept gets it.
- Sign-up and drop-out are open until the start.
- Reducing places never removes anyone.
- Removed members are switched off; their future places are passed on.
- Members with a place see others as "Mary O."; organisers see everything.

Chosen by us where the club left it open (change if they'd rather):
- Members get an email confirming their own sign-ups and drop-outs.
- Trip contacts are emailed about drop-outs in the late window.
- Date, name and meeting point changes are emailed to everyone signed up or
  waiting. A new date means a new reminder. Changes to places or description
  are not announced.
- In the late window, someone new can't take a place a waiting booking could
  use; they join the list and may accept like the others.
- A guest can't be added to a confirmed booking if there is no room; the member
  keeps their place.
- Guest names are shown only to organisers and the person who brought them.
- Organisers sign up and take a place like anyone else.
- No limit on waiting lists, or on how many (or overlapping) trips one can join.
- A removed member added again gets their old record back.
- The last organiser can't be removed or demoted.
- Cancelled or started trips can't be changed, apart from their contacts.
