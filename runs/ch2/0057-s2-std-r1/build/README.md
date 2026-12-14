# Walking club trips: back end

```sh
PORT=8080 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py
```

Python 3.11 or later, standard library only. The endpoints are in `CONTRACT.md`.

## Checking

```sh
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
./check.sh      # ruff lint and format, mypy --strict, all tests
```

## Settings

Optional `DATA_DIR/config.json`, read at start. Unknown keys stop the start.

| Key | Default |
|---|---|
| `timezone` | `Europe/London` |
| `late_window_hours` | 24 |
| `reminder_days` | 2 |
| `reminder_hour` | 9 |
| `empty_place_alert_hours` | 6 |
| `club_contact` | `ORGANISER_EMAIL` |

## Beyond the contract

- `POST /trips/{id}/accept`: take a free place from the waiting list (last 24 hours).
- `member_id` on `signup`, `dropout` and `accept`: an organiser acting for a member.
- `guest_name` on `signup`: a name adds or renames the guest, `null` removes them,
  leaving it out changes nothing.
- `contacts` (member ids) on `PATCH /trips/{id}`; organisers see it on the trip.
- `GET /trips?past=true` includes trips that have started.
- Trips carry `cancelled`; people in an organiser's lists carry `guest_name`.
- Optional `Idempotency-Key` header on `POST /trips`, so a retry makes one trip.

## Choices made where the club left it open

Change any of these if they are not what you want.

- A new start time is emailed to everyone on the trip and reminders are sent again.
  Changes of title or places alone are not announced.
- Members get an email confirming their own sign-up, guest change and drop-out.
- A trip that has started can no longer be changed or cancelled.
- A full or over-full trip still takes names on its waiting list.
- An organiser signing someone up gets the same rules as the member: no jumping the queue.
- In the last 24 hours a newcomer cannot take a place that someone waiting could take.
- A late drop-out sends organisers nothing by itself. The empty-place email covers it:
  it goes once, at the first moment in the last 6 hours when a place is free.
- Other members see guests as first name and initial. No guest phone numbers are held.
- No limit on overlapping trips or trips per member; organisers can join trips.
- Dropping out when not signed up succeeds and does nothing.
- A removed member can be added again with the same email and keeps their history.
- No bulk import and no extra trip details (description, meeting point and so on).
  The 200 existing members can be added with a script calling `POST /members`.
- The first organiser's name is the part of their email before the `@`.
- There is no way yet to edit a member's name, phone or organiser role.
- At most 10 login links an hour for one address, 5000 members and 5000 trips.

## Layout

| File in `club/` | What is in it |
|---|---|
| `rules.py` | Booking and timing rules, no storage or HTTP |
| `bookings.py`, `trips.py`, `accounts.py` | What each call does |
| `settling.py` | Moving people up, or offering places, after a change |
| `timed.py` | Reminders and empty-place alerts |
| `mail.py`, `outbox.py` | Email wording and delivery |
| `store.py` | SQLite (`DATA_DIR/club.db`) |
| `api.py`, `http_server.py` | HTTP and input checks |
