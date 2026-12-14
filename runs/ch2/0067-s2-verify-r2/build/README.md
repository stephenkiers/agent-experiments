# Walking club trips

The back end for trip sign-ups: members, trips, waiting lists and emails.
Python 3.9+ and nothing else (it uses the computer's time zone database).

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
```

It listens on `127.0.0.1` only. To put it on the internet, run it behind a web
server that provides HTTPS. Everything is saved under `DATA_DIR` (`club.db` and
`outbox/`). **Nothing here sends email**: each message is a JSON file in
`outbox/`, and something else has to send it. Those files include login links,
so keep the folder private. Back up `club.db`.

Loading existing members from a CSV file (`name,email,phone`):

```sh
DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 import_members.py members.csv
```

The first organiser is created with the name "Organiser"; change it with
`PATCH /members/{id}`.

## Settings

`config.json`, or `DATA_DIR/config.json` to override it without editing the
code. Restart after a change.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Time zone for emails and reminders |
| `late_window_hours` | 24 | This close to the start, free places are offered, not filled |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder: 09:00, two days before |
| `empty_place_alert_hours` | 6 | When to tell contacts a place is still empty |
| `club_contact` | first organiser | Gets that email if a trip has no contacts |
| `login_url` | `https://club.example/login` | The page login links point to |

## API

`CONTRACT.md` describes the main calls. Send `Authorization: Bearer <session>`.
Refusals are a 4xx status with `{"error": "..."}`, worded to show to people.

Beyond the contract:

| Call | Who | |
|---|---|---|
| `GET /members` | organiser | Everyone, including removed members (`active: false`) |
| `PATCH /members/{id}` | organiser | `name`, `phone` |
| `GET /trips?past=true` | logged in | Include past trips |
| `POST /trips/{id}/signup` | member | `guest_name` adds or renames a guest; `null` or `""` removes |
| `POST /trips/{id}/accept` | member | Take a free place from the waiting list |
| signup, accept, dropout | organiser | `member_id` to act for someone |
| `POST /trips`, `PATCH /trips/{id}` | organiser | Optional `description` (meeting point, cost...) |
| `PATCH /trips/{id}` | organiser | `contacts`: list of organisers' ids |

Trips also carry `description`, `cancelled`, `my_status` (`going`, `waiting` or
null), `my_guest_name` and `my_position`. `GET /trips/{id}` gives organisers
`going`, `waiting` (each with `guest_name`) and `contacts`; a member with a
place gets `going` with first names and initials only.

## Rules

Agreed with the club:

- A booking is a member and at most one guest. They go, or wait, together.
- Free places go to the waiting list in order. A pair that doesn't fit is passed
  over but stays where it is.
- In the last 24 hours nobody is moved up. Everyone waiting is emailed, and
  the first to accept gets the place. A pair is told if there isn't room for
  both.
- Drop-outs and sign-ups are allowed until the trip starts.
- Cutting places below the number going removes nobody.
- A removed member is switched off, not erased, so past trips still show them.

Decided where the club left it open. **Worth checking with them:**

- In the last 24 hours, a newcomer can't take a free place that someone waiting
  could use. They join the list and are offered it too. The same goes for adding
  a guest.
- An organiser signing someone up for a full trip puts them on the waiting list.
- A waiting member can add a guest only if there is room for both.
- A change of title or start time emails everyone booked. A change of start time
  also means a new reminder.
- Members get an email confirming their own sign-ups and drop-outs.
- The empty-place email is checked at the 6-hour mark. A place freed after that
  sends organisers nothing, and nor does any other late drop-out. A trip created
  or moved to less than 6 hours ahead gets no such email.
- No limit on trips per member, including ones on the same day. Organisers can
  sign up like anyone else.
- Re-adding a removed member's email restores their old record. The only
  organiser can't be removed.
- Guests need a name only; the member's phone number is the contact.
- There is no way yet to change a member's email address or organiser status
  (remove them and add them again, which drops their future bookings).

## Code

`club/api.py` routes requests, `bookings.py` has the waiting-list rules,
`timed.py` the reminders and alerts, `messages.py` every email's wording,
`store.py` the database. Tests:

```sh
python3 -m unittest discover -s tests
```
