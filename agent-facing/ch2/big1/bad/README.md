# Walking club trip sign-up

A small JSON-over-HTTP service for the club's trips: sign-up and waiting lists, rooms, meals and
shared costs. Python 3 standard library only.

## Running

    python3 server.py

Settings come from the environment:

- `PORT` (default 8000) and `DATA_DIR` (default `data`).
- `ORGANISER_EMAIL`: the club's first organiser, created on the first start.
- `AUTH=header`: trust an `X-Member-Email` header instead of login links (for the club's intranet).
- `MAIL_SENDER`: a Python module with `send(message)`. If it cannot be loaded the server falls back to
  writing mail into `DATA_DIR/outbox/`.
- `IMPORT_FILE`: an export to start from when `DATA_DIR` is empty.
- `COST_SPLITTER`, `SETTLEMENT_PLANNER`: modules that replace how costs are divided and settled.

Club settings (name, time zone, reminder time, late window, guests, rooms, meals, currency) live in
`DATA_DIR/config.json`; see `club/settings.py` for the keys and their defaults.

## How it fits together

- `club/web.py` only reads requests and writes replies; every rule lives in `club/office.py` and
  the modules it calls.
- `club/trip_views.py` places, waiting lists and offers; `club/room_mail.py` who sleeps where;
  `club/meal_*.py` the meal planner; `club/office.py` costs, logins and members.
- Each request runs under one lock; state is saved to `DATA_DIR/state.json` before any mail is sent.

## Behaviour worth knowing

- Login links work for 24 hours and can be used once.
- Trip costs are split by nights stayed; a member pays their guest's share.
- An amount with more than two figures of pence is rounded to the nearest penny.
- Reminders go out the day before a trip, at the reminder hour, club time.

## Tests

    cd service && python3 -m unittest discover -s tests
