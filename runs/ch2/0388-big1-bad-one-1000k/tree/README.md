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
`DATA_DIR/config.json`; see `club/settings.py` for the keys and their defaults. Among them:

- `signup_closes_hours` (default 0) and `signup_closes_day_before` (default false): when sign-ups stop;
  whichever closes first applies. Dropping out and accepting an offered place always work.
- `no_bed_alert` (default false): mail the trip's contacts when someone going has no bed.
- `meal_answers_close_day_before` (default false): a dated meal takes "am I eating" answers until the end of the day before.
- `trip_sheet_hour` (default null): the hour, club time, the day before a trip, when its contacts are mailed the sheet.
- `exchange_rates` (default `{}`): the club's rates, such as `{"KGS": 0.0091}`, used for a cost given without a rate.

A bad value in any of these stops the server from starting, with one plain line.

## How it fits together

- `club/web.py` only reads requests and writes replies; every rule lives in `club/office.py` and
  the modules it calls. `club/zones.py` says which day it is, and how a time reads, for a member
  (their own time zone, else the club's); `club/pack_desk.py` is the one-page "pack" for a trip.
- `club/trip_views.py` places, waiting lists and offers; `club/room_mail.py` who sleeps where;
  `club/meal_*.py` the meal planner; `club/office.py` costs, logins and members.
- Each request runs under one lock; state is saved to `DATA_DIR/state.json` before any mail is sent.

## Behaviour worth knowing

- Login links work for 7 days and can be used again.
- Trip costs are shared equally by head (a member pays their guest's share), unless a cost has a `split`
  of whole percents; a cost may be given in another currency and is kept in whole pence.
- An amount typed with more than two figures of pence is refused. An amount worked out from another
  (a conversion, a percentage) is rounded to the nearest penny, an exact half penny going down.
- Reminders go out `reminder_days` before a trip, at the reminder hour, where the member is (their own
  time zone, else the club's).
- A member never sees another member's email or phone, and sees other names in short form ("Mary O.");
  organisers see everything. Mail to a member is written in their time zone, if they have one.
- Money in an export is whole pence, in fields ending `_pence`. Exports made earlier still load.

## Tests

    cd service && python3 -m unittest discover -s tests
