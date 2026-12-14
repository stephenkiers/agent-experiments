# Walking club sign-ups

The back end for booking places on club trips. Python 3.11 or later, standard library only.

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests
```

No mail is actually sent: each email is written to `DATA_DIR/outbox/` as a JSON file.

## Settings

`DATA_DIR/config.json` is created on first start. Edits apply without a restart. If an edit is
invalid, the server logs why and keeps the last good settings (the defaults, if it has just
started).

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used for every time shown or emailed |
| `late_window_hours` | `24` | How long before a trip automatic promotion stops |
| `reminder_days` | `2` | Reminder is sent this many days before the trip |
| `reminder_hour` | `9` | ...at this hour, club time |

Everything is kept in `DATA_DIR`; back up the whole folder. `DATA_DIR/now.txt`, if present,
overrides the clock (for testing only).

## API

`CONTRACT.md` describes the main calls. In addition:

- `POST /trips/{id}/accept` takes a free place from the waiting list.
- `signup`, `dropout` and `accept`: organisers may add `"member_id"` to act for someone.
- `signup` takes an optional `"guest_name"`. Sign up again with it to add or rename a guest, or
  with `null` to remove one. Leaving it out changes nothing.
- `GET /trips?past=true` includes trips that have started.
- `GET /members` (organisers) lists current members and their ids.
- Trips also have `cancelled` and `your_booking` (your status, position and guest, or `null`).
- `starts_at` is returned in club time with its offset, e.g. `2027-05-01T09:00:00+01:00`. A time
  sent without an offset is read as club time.

## Rules

**Places**
- Signing up closes, and dropping out stops, when the trip starts.
- A booking with a guest needs two places. A guest never goes without their member.
- A free place goes to the first person waiting who fits. A pair that is skipped keeps its position.
- In the late window nobody is moved up. Everyone waiting is emailed, and the first to accept
  gets the place. New sign-ups and added guests can't jump ahead of someone waiting who fits.
- Reducing the places never removes anyone.
- Organisers follow the same rules when signing people up, and can sign up themselves.
- A member may be booked on trips that overlap.

**Email**
- Members get an email for every change to their booking, including ones they make themselves.
- A change of title or date/time is emailed to everyone going or waiting, as is a cancellation.
  A change in the number of places is not; anyone it moves up hears about that.
- Reminders go to people with a place (at once if they book after reminder time). A trip moved to
  a new date gets a new reminder.
- Organisers get no extra notifications.

**Members and trips**
- Removing a member frees their future places, keeps their history and sends them nothing. Adding
  the same address again restores them. The last organiser can't be removed.
- Cancellation is final; create a new trip instead.
- Login links last 7 days and can be reused. A login lasts 90 days.

## Layout

| File | Contents |
|---|---|
| `club/web.py` | Routes, permissions, reminder timer |
| `club/bookings.py` | Places, guests and the waiting list |
| `club/trips.py`, `club/members.py` | Trips; members and logins |
| `club/reminders.py`, `club/emails.py` | When reminders are due; all email wording |
| `club/store.py`, `club/settings.py` | Database and outbox; settings and clock |
| `club/fields.py`, `club/errors.py` | Input checking |
