# Walking club trips

Back end for trip sign-ups, waiting lists and reminders. Python 3.9+, standard library only.

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest                                  # tests
DATA_DIR=data python3 import_members.py members.csv  # columns: email,name,phone
```

Emails are written as JSON files to `DATA_DIR/outbox/`; something else has to send them.
The server only listens on 127.0.0.1, so put it behind a web server that provides HTTPS.
Back up `DATA_DIR`.

## Settings

`config.json`, overridden by `DATA_DIR/config.json`. Restart after changing.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for reminders |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `late_window_hours` | 24 | Inside this, free places are offered rather than given |
| `empty_place_alert_hours` | 6 | When trip contacts hear about empty places |
| `club_contact` | (empty) | Used if a trip has no contacts; empty means `ORGANISER_EMAIL` |

## API

JSON in and out. A refusal is a 4xx with `{"error": "..."}`. All calls except `/health`
and the two login calls need `Authorization: Bearer <session>`.

| Call | Who | Notes |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` `{email}` | anyone | Always 200, so it does not reveal who is a member |
| `POST /login` `{token}` | anyone | Link lasts 7 days and can be reused; session lasts 90 |
| `GET /members` | organiser | Current members |
| `POST /members` `{email, name, phone, organiser}` | organiser | |
| `PATCH /members/{id}` `{name, phone}` | organiser | |
| `DELETE /members/{id}` | organiser | Switches off; history is kept |
| `GET /trips` | member | `?past=true` adds past trips |
| `GET /trips/{id}` | member | Includes `my_booking` if you have one |
| `POST /trips` `{title, starts_at, places}` | organiser | |
| `PATCH /trips/{id}` `{title, starts_at, places, contacts}` | organiser | `contacts`: organiser ids |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` `{guest_name}` | member | |
| `POST /trips/{id}/accept` `{without_guest}` | member | Only inside the late window |
| `POST /trips/{id}/dropout` | member | |

Organisers can add `member_id` to `signup`, `accept` and `dropout` to act for someone.

## How booking works

- A member may bring one named guest. The two are one booking: both go or both wait.
- When places free up, people waiting are moved up in order. A pair that does not fit is
  passed over but stays first.
- In the late window nobody is moved up. Everyone waiting is emailed and the first to
  accept gets the place. A pair can accept one place with `without_guest: true`.
- To add or rename a guest, sign up again with `guest_name`. Send `null` to remove the guest.
  Signing up again without `guest_name` changes nothing.

## Decisions to check with the club

The client left these open or did not mention them.

- **Late window:** while anyone is waiting, newcomers join the list, and members with a
  place cannot add a guest.
- **Organisers adding people:** the normal rules apply, so a full trip means the waiting list.
- **Waiting member adds a guest:** they keep their place in the queue.
- **Emails:** members get one for their own sign-ups and drop-outs. A new start time emails
  everyone booked; a new title or number of places does not. Removed members get none.
- **Reminders:** one per start time. After a move, people already reminded are reminded
  again only if the new reminder time is still ahead. Dropping out and rejoining does not
  repeat it.
- **Late drop-outs:** organisers are not told, except by the one empty-place email, which
  also goes if a place first empties after the check time.
- **Started trips:** bookings, start time and places are frozen.
- **Members' view:** the `going` list leaves out the viewer, and shows guests as first name
  and initial.
- **No limits** on overlapping trips or trips per member. Organisers can sign up like anyone.
- **Trip details** such as meeting point or cost are not stored.
- **Re-adding** a removed email restores the old record. The CSV import never does this.
