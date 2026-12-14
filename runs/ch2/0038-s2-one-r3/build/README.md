# Walking club trips

The back end for signing up to club trips. Python 3.9 or later, standard library only.

    PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
    python3 -m unittest discover tests

The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of
it. It does not send mail itself: each message is written as a JSON file in
`DATA_DIR/outbox/` for something else to send. Back up `DATA_DIR`.

## Settings (`config.json`, read at start-up)

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Time zone used in emails and for the reminder hour |
| `late_window_hours` | 24 | Within this of the start, nobody is moved up automatically |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes, in club time |
| `empty_place_alert_hours` | 6 | When the trip's contacts hear about empty places |
| `club_contact` | `ORGANISER_EMAIL` | Used when a trip has no contacts left |

## Loading the existing members

    DATA_DIR=data python3 import_members.py members.csv    # columns: email,name,phone

## Notes for whoever builds the screens

The calls in `CONTRACT.md`, plus:

- `POST /trips/{id}/accept`: take an offered place.
- `POST /trips/{id}/signup` with `guest_name` books or adds a guest. A different
  name renames the guest, `null` removes them, leaving it out changes nothing.
- Organisers add `member_id` to `signup`, `dropout` or `accept` to act for someone.
- `PATCH /trips/{id}` also takes `contacts`, a list of organisers' ids.
- `GET /members` (organisers): current members and their ids.
- `GET /trips` leaves out past trips; `?past=true` includes them.
- Trips have `cancelled` and `my_booking` (`null`, or `status`, `position`, `guest_name`).
- A member with a place gets `going` as `[{"name": "Mary O."}]`, guests included.
  Organisers get `going`, `waiting` (each with `guest_name`) and `contacts`.
- Refusals are `{"error": "..."}`, worded so they can be shown to the user.

## Rules we chose where the club had not decided

Please check these with the committee; each is easy to change.

- Members get an email confirming their own sign-ups and drop-outs.
- A change of start time emails everyone booked or waiting. Title and place
  changes don't. The reminder is sent again for the new time if it is not already due.
- An organiser booking someone onto a full trip puts them on the waiting list.
- In the last 24 hours a newcomer can't take a free place ahead of people waiting
  who could use it: they join the list and get the offer too. The same applies to
  adding a guest.
- A pair is only offered a place when there is room for both.
- The empty-place email also goes if a place opens up after the 6-hour mark
  (once per trip). There is no other alert to organisers about late drop-outs.
- Adding a removed member's email again restores their old record.
- The last organiser can't be removed.
- Organisers can join trips like anyone else. There is no limit on how many trips
  a member is on, including two on one day.
- Guests are listed by first name and initial; no phone number is kept for them.
- Trips have no description, meeting point or cost yet.
- A trip that has started or been cancelled can't be changed.
