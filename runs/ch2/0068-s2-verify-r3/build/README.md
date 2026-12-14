# Walking club trip bookings

The back end for signing up to club trips: JSON over HTTP, Python 3.9 or later,
standard library only.

## Running it

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

It listens on 127.0.0.1 only, so put it behind a web server that provides HTTPS.
Everything is kept in `DATA_DIR`: the database `club.db` (back this up) and
`outbox/`, where each email is written as a JSON file. **Nothing is actually sent**:
something else has to pick those files up and post them.

Tests (they start the server on spare local ports): `python3 -m unittest discover tests`

## Settings

`config.json` here, overridden by `DATA_DIR/config.json`. Restart after changing.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `late_window_hours` | 24 | Inside this, free places are offered rather than given |
| `reminder_days`, `reminder_hour` | 2, 9 | Reminder goes this many days before, at this hour |
| `empty_place_alert_hours` | 6 | Tell the trip contacts about empty places this long before |
| `club_contact` | `ORGANISER_EMAIL` | Gets those alerts if a trip has no contacts |

## The API

Log in with `POST /login/request` then `POST /login`, and send
`Authorization: Bearer <session>` with everything else. Refusals are a 4xx status
with `{"error": "..."}`, worded so a screen can show it to the member.

| Call | Who | Notes |
|---|---|---|
| `GET /members` | organiser | Current members, with ids |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | `name`, `phone` |
| `DELETE /members/{id}` | organiser | Switches the member off |
| `GET /trips` | member | `?include_past=true` adds trips that have started |
| `GET /trips/{id}` | member | What is listed depends on who asks |
| `POST /trips` | organiser | `title`, `starts_at`, `places`, optional `description` |
| `PATCH /trips/{id}` | organiser | Any of those, plus `contacts` (organisers' member ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | Optional `guest_name`; `null` removes the guest |
| `POST /trips/{id}/dropout` | member | |
| `POST /trips/{id}/accept` | member | Take a place offered in the last day |

For the last three, an organiser can add `member_id` to act for someone else.

Each trip has `id`, `title`, `description`, `starts_at`, `places`, `places_taken`,
`cancelled` and `my_booking` (`null`, or `status`, `position` and `guest_name`).
`GET /trips/{id}` adds `going`, `waiting` and `contacts` for organisers. A member with
a place gets `going` as first names and initials; others get only the count.

## How it behaves

The rules the club chose:

- A freed place goes to the first person waiting. In the last 24 hours, everyone
  waiting is emailed instead and the first to accept gets it.
- One guest per booking. Member and guest are never split; a pair that doesn't fit is
  skipped but stays first in line. A guest can't be added if there's no room.
- Sign-up and drop-out are open until the trip starts.
- Reducing places removes nobody.
- Removed members are switched off, and past trips still show them.

Choices made where the club left it open (change them if they're wrong):

- **Last day:** someone new can't take a place ahead of people waiting for it; they
  join the list, get the same offer, and can accept. If nobody waiting can use it,
  they get it directly. The same goes for adding a guest. A member with a guest is
  emailed about a single free place too, and told they would have to come alone.
- **Organisers adding people** follow the same rules as everyone: a full trip means
  the waiting list. To squeeze someone in, raise the number of places.
- **Start time changes** email everyone booked or waiting, and the reminder is sent
  again for the new time. Other changes send nothing.
- **Members get a confirmation** of their own sign-ups, drop-outs and guest changes.
- **Guests** can be renamed or removed until the trip starts. No phone number is kept
  for them. Members with a place see them as first name and initial.
- **Empty-place alert** is sent once per trip, the first time a place is empty in the
  final hours. Organisers get no other drop-out emails.
- **A cancelled trip** stays in the list until its start time, then counts as past.
- **No limit** on how many trips a member is on, including ones that clash.
  Organisers can sign up like anyone else.
- **Re-adding a removed member** with the same email restores their old record.
  Removal sends them no email. The last organiser can't be removed.
- **Members are added one at a time.** To load the existing list, script
  `POST /members` once per person.
- The first organiser starts with the name "Organiser"; change it with
  `PATCH /members/{id}`.
