# Change 27: my trips by date, with my room

Members want to see their trips by day and know their room at a glance.

- Each entry in `GET /me/trips` also has `date`, the trip's start date written `YYYY-MM-DD`, and
  `room`: the caller's room as `GET /trips/{id}/cabins` shows it to them, or null.
- `GET /me/trips?date=YYYY-MM-DD` lists only the entries whose `date` is that day. A value that is
  not a date is refused with 400 and a plain `message`.
- Everything else `GET /me/trips` promised still holds: which trips, their order, `status` and
  `position`.
