# Walking club bookings

The back end for booking places on club trips. Python 3, standard library only.

    ORGANISER_EMAIL=you@example.org python3 server.py

| Setting | Default | Meaning |
|---|---|---|
| `PORT` | 8000 | Port to listen on (127.0.0.1 only) |
| `DATA_DIR` | `data` | Where everything is kept |
| `ORGANISER_EMAIL` | none | First organiser. Needed until the club has one |

The first organiser is named after the part of the address before the `@`.

## Calls

`CONTRACT.md` describes the main calls. In addition:

- `GET /members` (organiser): the members, with their ids.
- `POST /logout`: ends the current session.
- Trips also carry `cancelled`, `your_status` (`going`, `waiting` or null) and
  `your_position`, so a screen can show where the viewer stands.

## Club rules

These were not specified, so check them with the club.

- The waiting list is first come, first served, and people move up automatically.
- If places are reduced, the last to sign up go to the front of the waiting list.
- Sign-up, drop-out and changes to a trip close when the trip starts.
- Reminders go to people with a place, 24 hours before. Anyone who gets a place
  later than that is reminded straight away.
- Changing a trip's title or time emails everyone signed up or waiting.
- A removed member loses their places on upcoming trips. Their name stays on
  past ones.
- Organisers can sign up for trips like any member. There is always at least one.
- Members see how full a trip is, not who is on it. Only organisers see names
  and phone numbers.
- Login links work once and last an hour (at most five unused per person).
  Sessions last 180 days.
- Times in emails are shown in UTC.

## Code

| File | Contents |
|---|---|
| `club/app.py` | Start-up and the background timer |
| `club/web.py` | Routes, JSON, permissions |
| `club/trips.py` | Trips, sign-ups, waiting list |
| `club/members.py`, `club/auth.py` | Membership and logging in |
| `club/reminders.py` | Trip reminders |
| `club/messages.py` | The wording of emails |
| `club/mail.py` | Writes email to the outbox |
| `club/db.py` | Database tables and transactions |
| `club/validation.py`, `club/clock.py`, `club/errors.py` | Small helpers |

Whether someone is going or waiting is not stored. It is worked out from the
order of sign-ups and the number of places.

## Running it for real

- Email is only written to `DATA_DIR/outbox/`, one JSON file each. To send it,
  change `deliver()` in `club/mail.py`.
- The server speaks plain HTTP on the local machine. Put a web server that
  provides HTTPS in front of it.
- `DATA_DIR` holds personal details and login links. Keep it private and back up
  `club.db`.
- A file called `now.txt` in `DATA_DIR` overrides the clock. It is for testing.

## Tests

    python3 -m unittest discover tests

They start the server on a free local port.
