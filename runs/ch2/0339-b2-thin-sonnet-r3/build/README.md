# Club trips

The back end for the walking club's trips: sign-ups, waiting lists, login links
and email. Python 3, standard library only (tested on 3.14).

```sh
ORGANISER_EMAIL=you@example.org PORT=8000 DATA_DIR=data python3 server.py
python3 -m unittest discover tests
```

The server listens on 127.0.0.1 only, so put a web server with HTTPS in front of it.

**Email is not actually sent.** Each message is written to `DATA_DIR/outbox/`
as JSON (`to`, `subject`, `body`, `kind`). Something else has to deliver and
then delete those files. They include working login links, so keep `DATA_DIR`
private. Back up `DATA_DIR/club.db`.

## Settings

`config.json`, optionally overridden by `DATA_DIR/config.json`. Restart after a change.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `late_window_hours` | 24 | This close to the start, free places are offered, not filled |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes out |
| `empty_place_alert_hours` | 6 | When contacts are told of empty places |
| `club_contact` | empty | Gets organiser mail for a trip with no contacts. If empty, `ORGANISER_EMAIL` does |

## Adding the existing members

```sh
DATA_DIR=data python3 import_members.py members.csv   # header row: email,name,phone
```

## API

JSON in and out. Everything except `/health` and the two login calls needs
`Authorization: Bearer <session>`. Refusals are 4xx with `{"error": "..."}`,
worded so that a screen can show them.

| Call | Who | Body |
|---|---|---|
| `GET /health` | anyone | |
| `POST /login/request` | anyone | `email` |
| `POST /login` | anyone | `token` |
| `GET /members` | organiser | |
| `POST /members` | organiser | `email`, `name`, `phone`, `organiser` |
| `PATCH /members/{id}` | organiser | `name`, `phone`, `organiser` |
| `DELETE /members/{id}` | organiser | |
| `GET /trips` (`?past=true` to include past trips) | member | |
| `GET /trips/{id}` | member | |
| `POST /trips` | organiser | `title`, `starts_at`, `places`, `description`, `meeting_point` |
| `PATCH /trips/{id}` | organiser | any of the above, and `contacts` (organisers' ids) |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `guest_name`, `member_id` |
| `POST /trips/{id}/dropout` | member | `member_id` |
| `POST /trips/{id}/accept` | member | `member_id` |

`member_id` lets an organiser act for someone else. On a second `signup`,
a new `guest_name` adds or renames the guest, `null` removes them, and leaving
it out changes nothing.

Trips also carry `cancelled`, `my_status` (`going`, `waiting` or null),
`my_guest_name` and, when waiting, `my_position`.

## Rules worth knowing

The client's answers are in `ANSWERS.md`. Where they left a choice open, this is
what was decided. Change any that the club would rather have otherwise.

**Waiting list and places**
- In the last 24 hours, if someone waiting could use a free place, a newcomer
  joins the list and gets the same offer, rather than taking it directly. A
  member with a place cannot claim it for a guest either.
- Offers go only to those who would fit (a member with a guest is not offered a
  single place).
- An organiser signing someone up for a full trip puts them on the waiting list.
  Raise `places` to get them on.
- A member already waiting can add a guest; they keep their position.
- No limit on trips per member, and no check for clashing dates.
- Organisers can sign up like anyone else.

**Email**
- Members get a confirmation for their own sign-ups, drop-outs and guest changes.
- People going or waiting are told of a new title, start time or meeting point.
  A change to `places` or the description sends nothing.
- A new start time brings a new reminder, unless its reminder time has already
  passed for someone who has had one; the change email covers that.
- Trip contacts are told when someone with a place drops out in the last 24 hours.

**Members and trips**
- Adding a removed member's email again restores their record.
- The last organiser cannot be removed or demoted.
- Guests appear to members as first name and initial. No guest phone numbers.
- A trip that has started cannot be cancelled, or have its time or places changed.
- The first organiser is named after their email address until changed with
  `PATCH /members/{id}`.
