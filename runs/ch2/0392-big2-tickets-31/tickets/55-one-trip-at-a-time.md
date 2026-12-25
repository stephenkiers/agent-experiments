# Change 55: how many days, and one trip at a time

People book the hut weekend and the Sunday walk, and then have to let one of them down.

- A trip has `days`, a whole number from 1 to 30; 1 is the default. `POST /trips` and
  `PATCH /trips/{id}` accept it; anything else is refused with 400 and a plain `message`. Changing it
  sends no mail.
- Every trip returned by `GET /trips` and `GET /trips/{id}`, and each entry in `GET /me/trips`, has
  `days` and `last_day`: the date of its last day, `YYYY-MM-DD`, as the reader's calendar has it. The
  first day is the date it starts there.
- `GET /me/trips?date=YYYY-MM-DD` now lists a trip on each of its days, not only the first. For trips
  of one day this is as before.
- A new setting in `DATA_DIR/config.json`: `one_trip_at_a_time`, true or false, default false, which
  changes nothing. Any other value stops the server from starting with one plain line.
- When it is true, two trips clash for a member if they have a day in common, counted by that
  member's calendar. Somebody going on a trip cannot sign up for one that clashes with it, not even
  to wait, whoever makes the sign-up: 409 and a plain `message` naming the trip they are going on.
  Accepting an offered place is refused in the same way. Trips that are cancelled do not count, nor
  do trips on which they are only waiting.
- So someone may wait for several trips that clash. Once they are going on one of them, they keep
  their position on the others, but a place that comes free there passes them by: they are not moved
  up and not offered it, for as long as the clash lasts.
- When a booking is transferred, the trip that is left does not count.
- Nobody loses a place because an organiser moves a trip, makes it longer or restores it.
- Adding a guest to a booking is not a new sign-up.
- The export (`GET /export`) carries `days`. An export made before this change must still load with
  `IMPORT_FILE`; its trips last one day.
