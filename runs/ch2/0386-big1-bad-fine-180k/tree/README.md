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
- A cost may carry `split`, a list of `{"member_id", "percent"}` (whole percents adding to 100, each member going, listed once). Only those members share it, by percent; the first listed gets any odd penny; guests take no part. `PATCH` with `split: null` shares it the usual way again.
- An amount with more than two figures of pence is rounded to the nearest penny.
- A member may have their own `timezone` (`PATCH /me`, `GET /me`). Mail to them writes times in it,
  with the zone's name in brackets, and their dates (the reminder day, a deadline given as a date, which
  lasts to midnight at the end of that date) are the calendar where they are; otherwise the club's.
- Organisers can hold a trip's room plan (`POST /trips/{id}/cabins/hold`, `.../release`). While held, members see
  no room and get no room mail; on release each person gets one mail that brings them up to date.
- A member only on a trip's waiting list gets no room or meal mail for it, unless they are a contact.
- `signup_closes_hours` (config, default 0 = open until the start): a sign-up, or a guest added, less than that many hours before the start is refused with 409. Dropping out and accepting an offered place still work.
- `signup_closes_day_before` (config, true or false, default false): when true, a sign-up is refused with 409 once the day before the trip (in the club time zone) has ended. If `signup_closes_hours` is also set, the earlier closing applies. Trips show `signup_closes_at` (UTC, or null when neither setting is on).
- A meal's cook gets a `meal_cook` mail (headcount, diet numbers, allergy words, never names) when they take the job with `.../volunteer`, and whenever an organiser or the cook asks with `POST /trips/{id}/meals/{meal_id}/brief`. No mail body ever holds another member's email address or phone number.
- `no_bed_alert` (config, default false): when true, each person going on a trip with rooms who is left without a bed is mailed (`no_bed`) once to the trip's contacts; again only if they get a bed and lose it. Mail to a trip's contacts goes one each to those who are still organisers; if none, to `club_contact`, else to `ORGANISER_EMAIL`.
- Reminders go out `reminder_days` before a trip's date, at `reminder_hour`, in the member's own time zone if they have one, else the club's. An organiser's `GET /trips/{id}` shows each going person's `reminder_at` (UTC).
- A guest's diet: `POST /trips/{id}/signup` takes `guest_diet` and `guest_allergies` (default `none`, none). Signing up again changes them. The guest counts under that diet in meals, shopping, cook mail and allergy flags. Exports made before this load with guests eating as `none`.
- `POST /trips/{id}/settle` may carry `pay_by` (`YYYY-MM-DD`; anything else is 400). `GET .../settlement` shows `pay_by` and each payment's `paid`; `POST .../settlement/paid` with `{"to": id}` (organisers may add `"from"`) marks it. Once a payer's pay-by date has ended (midnight at the end of that date in their time zone) with a payment unpaid, they get one `pay_late` mail and the contacts one `pay_late_contacts`, once per settlement. Reopening clears the date and the marks.
- `trip_sheet_hour` (config, a whole number 0 to 23, or null = off, the default; anything else stops the server starting): at that hour in the club's time zone on the day before the trip's date (club zone too), the trip's contacts get one `trip_sheet` mail: title, time, meeting point, each person going (with guest and room, or `no room`), diet counts and allergies. Once per trip; not for a cancelled trip, nor one created or moved after its sheet time. `GET /trips/{id}/sheet` (organisers only) returns `{"text": ...}`, the body as it would be mailed now.
- `exchange_rates` (config, an object from a three-capital-letter currency to a number above 0, default `{}`; anything else stops the server starting): a cost with `foreign_amount` and `currency` but no `rate` takes the club's rate, kept on the cost as text; with no club rate it is 400. Costs keep the rate they were recorded with. `GET /rates` (anyone logged in) returns `{"rates": {"KGS": "0.0091"}}`.

## Tests

    cd service && python3 -m unittest discover -s tests
