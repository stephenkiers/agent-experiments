# Walking club trip service

The back end for signing up to club trips: limited places, waiting list, guests,
emailed login links and reminders.  Python 3.11 or later, standard library only.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only.  Put a web server with HTTPS in front of it.
Email is not sent: each message is written to `DATA_DIR/outbox/` as a JSON file
(`to`, `subject`, `body`, `kind`, `reply_to`) for something else to deliver.
That sender must set Reply-To from `reply_to`.

`DATA_DIR` holds everything (`club.db` is the data), so back it up.

## Settings

`DATA_DIR/config.json`, read at start-up.  Everything is optional; restart after
changing it.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and `starts_at_local` |
| `reminder_days` | `2` | How many days before the trip the reminder goes |
| `reminder_hour` | `9` | At what hour of that day (0-23, club time) |
| `late_window_hours` | `24` | How long before the start automatic moves off the waiting list stop |
| `club_contact` | the first organiser | Address (or list) for replies when a trip has no contacts |
| `club_name` | `Walking Club` | Signature on emails |

## API, for whoever builds the screens

Request and reply bodies are JSON.  A refusal is a 4xx with `{"error": "..."}`.
Apart from `/health` and logging in, send `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` `{email}` | anyone | Same reply whether or not they are a member |
| `POST /login` `{token}` | anyone | Links last 7 days, sessions 90 |
| `GET /members` | organiser | Current members |
| `POST /members` `{email, name, phone, organiser}` | organiser | A removed member's email restores their record |
| `PATCH /members/{id}` | organiser | Any of those four fields |
| `DELETE /members/{id}` | organiser | Switches them off; history is kept |
| `GET /trips` (`?past=true`) | member | Soonest first |
| `GET /trips/{id}` | member | See below |
| `POST /trips` `{title, starts_at, places}` | organiser | Optional `details`, `contacts` |
| `PATCH /trips/{id}` | organiser | Any of the above |
| `POST /trips/{id}/cancel` | organiser | Cannot be undone |
| `POST /trips/{id}/signup` | member | Optional `guest_name`; call again to add or rename a guest |
| `POST /trips/{id}/accept` | member | Takes a place on offer |
| `POST /trips/{id}/dropout` | member | `{"guest_only": true}` removes just the guest |

Organisers may add `member_id` to `signup`, `accept` and `dropout`.

`details` is free text (meeting point, what to bring).  `contacts` is a list of
member ids who receive replies and late-dropout notices; it defaults to whoever
created the trip.

Each trip has `me`: `{"status": "none" | "going" | "waiting" | "offered"}`, with
`position` when waiting and `guest_name` if there is a guest.  Members with a
place also get `going` (first name and initial).  Organisers get `going`,
`waiting` (with phones and guest names) and `contacts`.

## Choices the club has not made yet

These were left to the developer.  Worth a look by the committee.

- Late dropouts are allowed; the trip's contacts are emailed.  Organisers get no
  other email.
- Members get an email confirming their own sign-ups and dropouts.
- Changing a trip's name, date or details emails everyone signed up or waiting.
  Changing the number of places does not.  People keep their places.
- After a date change the reminder is sent again, unless its new time has passed.
- While a place is on offer, a new sign-up joins the waiting list (and may also
  accept it).
- A member and guest who are waiting can only take two places; removing the guest
  lets the member take one.
- A started trip cannot be changed by anyone, and a cancelled one cannot be
  reopened.  A trip counts as past once it starts.
- Emails and reminders go at once, at any hour.
- Other members do not see guests' names.
- There is always at least one organiser.
- Not built: bulk import of members, members editing their own details,
  attendance, a sign-up history, sign-up opening dates, overlap checks, deleting
  old phone numbers.

## Working on it

    python3 -m unittest

| File | What is in it |
|---|---|
| `club/trips.py` | Booking, waiting list and reminder rules |
| `club/members.py` | Members and logging in |
| `club/mail.py` | Wording of every email, and writing the outbox |
| `club/app.py` | Routes and permissions |
| `club/web.py` | HTTP |
| `club/db.py` | Database tables |
