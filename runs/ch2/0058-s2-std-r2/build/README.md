# Walking club trips

The back end for signing up to club trips. Python 3.12+, standard library only.

```sh
PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
```

It listens on 127.0.0.1 only, so put a web server with HTTPS in front of it. Email is not sent:
each message is written to `DATA_DIR/outbox/` as JSON for something else to deliver.
Back up `DATA_DIR`.

## Checking a change

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python3 check.py        # ruff, mypy --strict, tests
```

## Config

`config.json` (or the file named by `CONFIG_FILE`). All fields are optional and are checked at startup.

| Field | Default | Meaning |
|---|---|---|
| `timezone` | `Europe/London` | Club time, used in emails and for reminders |
| `late_window_hours` | 24 | This close to the start, places are offered rather than filled |
| `reminder_days`, `reminder_hour` | 2, 9 | When reminders go |
| `empty_place_alert_hours` | 6 | When contacts hear of empty places |
| `club_contact` | `ORGANISER_EMAIL` | Gets that alert if a trip has no contacts |

## API

`CONTRACT.md` has the main calls. In addition:

| Call | Notes |
|---|---|
| `POST /trips/{id}/accept` | Take an offered place |
| `member_id` on signup, accept, dropout | Organisers only: act for a member |
| `guest_name` on signup | Adds or renames a guest; `null` removes; leaving it out changes nothing |
| `contacts` on `PATCH /trips/{id}` | List of organiser ids |
| `GET /trips?past=true` | Include past trips |
| `Idempotency-Key` header on `POST /trips` | A retry returns the same trip instead of making another |

`GET /trips/{id}` also returns `your_booking`. Organisers get `guest_name` on each person and
`contacts`. A member with a place gets `going` as `{"name": "Mary O.", "guest_name", "you"}`.

## Decisions made where the client left it to us

Change any of these if the club would rather.

- A new start time sends a new reminder. A new title or start time emails everyone booked;
  a change of places emails only those whose own booking moves.
- Members get an email for their own sign-ups, waiting-list joins and drop-outs.
- The empty-place alert also fires if a place empties after the alert time. Once per trip.
- An organiser signing someone up follows the same rules as the member: a full trip means the
  waiting list. Raise `places` first to fit them in.
- While people are waiting for a free place, a newcomer joins the list behind them.
- Only people whose booking fits are emailed an offer (a pair is not offered one place).
- A guest can be renamed or removed until the start. Organisers see no guest phone number.
- Overlapping trips and any number of bookings are allowed. Organisers can go on trips.
- Re-adding a removed member's email restores the same record.
- The only organiser cannot be removed. Started and cancelled trips cannot be changed.
- Trips have no extra details, and there is no bulk import: add members with `POST /members`.
  The first organiser is named "Organiser" and has no phone number.
- Repeating a sign-up, drop-out, cancel or removal does nothing and succeeds.

## Layout

`rules.py` holds the club's rules with no storage or HTTP. `settle.py` applies them after each
change and on each clock tick. `trips.py` and `accounts.py` are the operations, `store.py` is
SQLite, `api.py` is HTTP, and `outbox.py` writes the mail.
