# Walking club trips

The back end for signing up to trips: places, waiting lists, login by emailed link, and reminders.
Python 3 standard library only (3.11 or later).

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
python3 -m unittest discover tests
```

`ORGANISER_EMAIL` is only used on the very first start, to create the first organiser (named
"Club Organiser" until changed). The server listens on 127.0.0.1 only and speaks plain HTTP, so
put it behind a web server with HTTPS.

## Settings

`DATA_DIR/config.json`, read at start-up, so restart after changing it. Every key is optional.

| Key | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | The club's time zone (IANA name) |
| `reminder_days` | `2` | Days before the trip that the reminder goes |
| `reminder_hour` | `9` | Hour of the day, club time, that it goes |
| `late_window_hours` | `24` | Within this, freed places are offered, not given out |
| `club_name` | `Walking Club` | Used in emails |
| `club_contact` | the organisers | Address, or list, for replies when a trip has no contacts |

## Data and email

Everything is in `DATA_DIR/state.json`; back that file up. It holds personal details and live login
sessions, so keep the folder private. Run only one server per `DATA_DIR`.

Each email is written to `DATA_DIR/outbox/` as JSON (`to`, `subject`, `body`, `kind`, `reply_to`).
Whatever delivers them must set `Reply-To` from `reply_to`, and may delete files once sent.
`DATA_DIR/now.txt`, if present, overrides the clock. It is for testing: never leave one in place.

## API, beyond CONTRACT.md

For whoever builds the screens:

| Call | Who | Notes |
|---|---|---|
| `GET /members` | organiser | Active members |
| `PATCH /members/{id}` | organiser, or yourself | `name`, `phone`; organisers also `email`, `organiser` |
| `POST /trips/{id}/accept` | waiting member | Take a place on offer |
| `GET /trips?past=true` | logged in | Include trips that have started |

- `POST`/`PATCH /trips` also take `details` (meeting point and so on, shown in emails) and
  `contacts` (member ids who get replies; the creator by default).
- `signup` takes `guest_name`. `dropout` with `{"guest_only": true}` removes just the guest.
- `signup`, `dropout` and `accept` take `member_id` when an organiser acts for someone.
- Trips also carry `starts_at_local`, `timezone`, `details`, `cancelled`, `contacts` and `me`
  (`status`: `going`, `waiting`, `offered` or `none`; `position` when waiting).
- A `starts_at` sent without an offset is read as club time.
- Organisers also get `history` on a trip: who did what, and when.

## Decisions to check with the committee

The client left these open, or did not cover them.

**Dropping out and changes**
- Members can drop out until the trip starts. A place given up in the late window is reported to
  the trip's contacts.
- Once a trip starts its list is frozen, for organisers too. It can't be cancelled after that.
- Changes to title, date or details are emailed to everyone going or waiting. Bookings are kept,
  and a new date gets a new reminder.
- A cancelled trip can't be reinstated; create a new one.

**Waiting list and guests**
- Someone new signing up while a place is on offer joins the waiting list, and can accept like
  anyone else on it.
- A pair can't accept a single place. The member can remove the guest and then accept.
- A guest can't be added to take a place that is on offer to the waiting list.
- Organisers follow the same limits and queue as members when signing someone up.
- There's no "you didn't get a place" email, and no limit on bookings or overlapping trips.

**People**
- Members get a confirmation of their own actions.
- Other members never see guests' names.
- At least one organiser must remain; otherwise organisers can be promoted, demoted or removed.
- A removed member who rejoins with the same email gets their old record back.
- Phone numbers are kept indefinitely.

## Not included

Bulk import of existing members (add them with `POST /members`), attendance records, payments, and
rate limiting on login requests (worth adding at the web server).

## Layout

| File in `club/` | What is in it |
|---|---|
| `trips.py` | Booking and waiting list rules |
| `members.py` | Members, login links, sessions |
| `views.py` | Who sees what |
| `mail.py` | The wording of every email |
| `reminders.py` | When reminders are due |
| `app.py` | Saving data and writing the outbox |
| `api.py` | URLs and HTTP |
