# Walking club trip sign-ups

The back end for trips with limited places: sign up, drop out, waiting list, email.
Python 3.9 or later, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest            # tests; they need no network port
```

Mail is not sent. Each message is written to `DATA_DIR/outbox/` as JSON
(`to`, `subject`, `body`, `kind`) for something else to deliver. Everything else is in
`DATA_DIR/club.db`; back up that file.

To add the existing members (a CSV whose first line is `email,name,phone`):

```sh
DATA_DIR=./data python3 import_members.py members.csv
```

## Settings

`config.json`, read at start-up. A `config.json` in `DATA_DIR` overrides it.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder goes this many days before, at this hour |
| `late_window_hours` | 24 | Inside this, nobody is moved up; waiting people are invited to accept |
| `empty_place_alert_hours` | 6 | Contacts are told if a place is still empty |
| `club_contact` | first organiser | Gets that alert when a trip has no contacts |

## API

`CONTRACT.md` has the main calls. All but `/health` and `/login...` need
`Authorization: Bearer <session>`. Refusals are `{"error": "a readable message"}`.
In addition to the contract:

- `POST /trips/{id}/accept`: take a free place from the waiting list.
- `member_id` in signup, dropout or accept: an organiser acting for a member.
- `guest_name` in signup: adds or renames a guest; `null` or `""` removes them.
  Leaving the field out changes nothing, so screens should omit it unless editing the guest.
- `contacts` (organisers' member ids) in `PATCH /trips/{id}`.
- `GET /trips?past=true` includes past trips.
- `GET /members` (organisers), including removed members (`active: false`).
- Trips also carry `cancelled` and `you` (your status, waiting position and guest, or `null`).
  Organisers see `contacts`, and each person's `guest_name`.

## Decisions to check with the club

These were left open, so change any that are wrong.

**Places and guests**
- In the last 24 hours, someone new joins the waiting list if a waiting person could take the
  free place, and can then accept like anyone else. A member with a place cannot add a guest
  into it either. If nobody waiting fits, the place goes to whoever asks.
- In that window a member with a guest is only invited when two places are free. To come
  alone, they remove the guest and then accept.
- Adding a guest while waiting keeps your place in the queue. Trips with one place take no guests.
- An organiser signing someone up to a full trip puts them on the waiting list. To squeeze
  them in, raise `places`.
- Moving a trip back out of the last 24 hours moves waiting people up at once.

**Emails**
- Members get a confirmation for their own actions as well as for changes made for them.
- A changed start time emails everyone going or waiting, and they get a new reminder.
  Title changes send nothing. Changes to places only email people whose own place changes.
- Leaving a trip and rejoining does not repeat the reminder.
- The empty-place alert is sent once per trip, immediately if a place empties after the
  alert time. There is no separate email to organisers about late drop-outs.
- Removing a member does not email them.

**Trips and members**
- Members may join overlapping trips, with no limit on how many. Organisers can join too.
- Trips have no description, meeting point, difficulty or cost yet.
- A new trip or start time must be in the future. Once started, a trip's time and places
  are fixed and it cannot be cancelled. A cancelled trip cannot be changed or revived.
- Adding a removed member's email again switches the same record back on, with the new
  details. Their old trips are not restored.
- The last organiser cannot be removed. Member details and roles cannot be edited yet
  (remove and add again, which frees their places). The first organiser's name is taken
  from their email address.
- Asking for a login link with an unknown address succeeds but sends nothing.

## Code

| File | What is in it |
|---|---|
| `club/bookings.py` | The place and waiting list rules, reminders and alerts. Start here. |
| `club/trips.py`, `members.py`, `auth.py` | Trips and what each person sees, members, logins |
| `club/api.py`, `web.py` | Endpoints and permissions; HTTP |
| `club/mail.py` | All email wording |
| `club/app.py`, `scheduler.py`, `db.py` | One transaction at a time, timed work, schema |

## Before going live

The server listens only on 127.0.0.1. Put it behind a web server that provides HTTPS and
limits how often `/login/request` can be called. The link address in the login email
(`https://club.example/...`) is fixed in `club/mail.py`.
