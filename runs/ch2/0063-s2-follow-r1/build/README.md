# Walking club trips

The back end for trip sign-ups: members, trips, waiting lists and email.
Python 3.10+, standard library only.

```sh
PORT=8000 DATA_DIR=data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests     # starts real servers on local ports
```

There is no mail server: each email is written to `DATA_DIR/outbox/` as JSON with
`to`, `kind`, `subject` and `body`. Something else needs to send them.
Back up `DATA_DIR/club.sqlite3`. The server listens on 127.0.0.1 only, so put
an HTTPS proxy in front of it.

## Settings

Edit `config.json`, or put overrides in `DATA_DIR/config.json`. Restart after a change.

| Setting | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for the reminder hour |
| `late_window_hours` | 24 | This close to a trip nobody is moved up automatically |
| `claim_hours` | 24 | How long a waiting pair has to claim a single place |
| `reminder_days`, `reminder_hour` | 2, 9 | When the reminder goes |
| `empty_place_alert_hours` | 6 | When contacts are told about empty places |
| `club_contact` | `ORGANISER_EMAIL` | Used if a trip has no contacts left |

## API

Send `Authorization: Bearer <session>` on everything except the two login calls
and `/health`. Errors are `{"error": "..."}` with a 4xx status.

| Call | Who | Notes |
|---|---|---|
| `POST /login/request` | anyone | `{email}`. Always 200, member or not |
| `POST /login` | anyone | `{token}`. Link lasts 7 days, session 90 |
| `GET /members` | organiser | Current members, with ids |
| `POST /members` | organiser | `{email, name, phone, organiser}` |
| `DELETE /members/{id}` | organiser | Switches the member off; history is kept |
| `GET /trips` | member | Upcoming, including cancelled; `?past=true` for all |
| `GET /trips/{id}` | member | Detail depends on who is asking |
| `POST /trips` | organiser | `{title, starts_at, places}`, optionally `contacts` |
| `PATCH /trips/{id}` | organiser | Any of those four; `contacts` is a list of organiser ids |
| `POST /trips/{id}/cancel` | organiser | |
| `POST /trips/{id}/signup` | member | `{guest_name}` optional; organisers may add `member_id` |
| `POST /trips/{id}/accept` | member | Claim a free place; organisers may add `member_id` |
| `POST /trips/{id}/dropout` | member | Organisers may add `member_id` |

For screens: every trip carries `cancelled` and `your_booking` (`null`, or
`status`, `guest_name`, and when waiting `position` and `offer_until`).

To change a guest, call `signup` again with the new `guest_name`. Send `null` or
`""` to remove the guest; leave the field out to keep them.

## How places are filled

The rules are described at the top of `club/waitlist.py`, which implements them.

## Choices made where the club had not said

Worth checking with whoever runs the club:

**Waiting list and guests**
- In the last 24 hours, a newcomer joins the list if others are already waiting,
  even if a place is free. They are told about it like everyone else.
- A pair accepting when only one place is free leaves the guest behind.
- A claim offer to a pair ends when the last 24 hours begin, if that is sooner.
- A member with a place can add a guest only if a newcomer could take that place.
  A member on the list can add one and keeps their position.
- Organisers cannot push someone into a full trip; they can raise `places`.

**Email**
- Members get a confirmation for their own actions.
- A change of title or start time emails everyone on the trip. A change of places
  only emails those it moves.
- If a trip is moved, the reminder and empty-place email are sent again if their
  new time is still ahead. Dropping out and rejoining does not repeat a reminder.
- An empty place appearing after the alert time is reported at once, if the trip's
  contacts have not already been told.
- Organisers are not emailed about late drop-outs. Removed members get no email.

**Members and trips**
- Organisers can sign up for trips. Overlapping trips and any number of trips are allowed.
- Adding a removed member's email again restores their old record.
- There must always be at least one organiser.
- Trips must be set in the future. There are no extra trip details (description,
  meeting point, cost).
- Guests have no phone number. Members who are going see guests as first name and initial.
- There is no bulk import: add members with `POST /members`.
