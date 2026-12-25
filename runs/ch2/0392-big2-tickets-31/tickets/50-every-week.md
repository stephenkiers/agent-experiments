# Change 50: the same walk every week

The Tuesday walk is typed in fifty times a year.

- `POST /trips` accepts `repeat`: `{"every_days": D, "times": N}`, D a whole number from 1 to 366 and
  N one from 2 to 52. It makes N trips, the first at `starts_at` and each next one D days later.
  Answers 201 with `{"id": <the first>, "ids": [...]}`, all of them, earliest first. A bad `repeat`
  is refused with 400 and a plain `message`, and no trip is made. Without `repeat`, the call and its
  reply are as today.
- Each trip starts at the same time by the clock in the club's time zone, also when the clocks have
  changed in between.
- Every trip has all the details given in the call. A detail that is a date (`answers_by`,
  `deposit_by`, `decide_by`) is moved on by as many days as the trip is.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `series`: the id of the first trip of
  its series, or null for one that is not in any. `GET /trips?series=N` lists only that series, with
  `past=1` those that have started too; a number no series has gives an empty list, and anything
  that is not a number is refused with 400.
- After that each one is a trip of its own: changing one changes no other, and people book each one
  separately. A copy of one of them is in no series.
- `POST /trips/{id}/cancel` accepts `{"series": "rest"}`. It then cancels that trip and every later
  one in its series that has not started, each just as if it had been cancelled by itself. One that
  is cancelled already is left alone. On a trip in no series it cancels just that trip. Any other
  value is refused with 400 and nothing is cancelled. Each is restored by itself.
- `GET /log` has an entry for each trip made and each trip cancelled.
- The export (`GET /export`) carries the series. An export made before this change must still load
  with `IMPORT_FILE`; its trips are in none.

Example: with the club in London, `starts_at` 2027-03-21T09:00:00Z, every 7 days, 3 times, gives
2027-03-21T09:00:00Z, 2027-03-28T08:00:00Z and 2027-04-04T08:00:00Z.
