# Change 53: walks for people who have done a few

A winter ridge is no place for a first outing.

- A trip has `needs_trips`, a whole number, 0 or more; 0 is the default. It also has
  `needs_trips_grade`, one of `easy`, `moderate` and `hard`, or null (the default). `POST /trips` and
  `PATCH /trips/{id}` accept them; a bad value is refused with 400 and a plain `message`. Every trip
  returned by `GET /trips` and `GET /trips/{id}` has both.
- A member's walks are the trips that `count` in `GET /me/history` counts, all years together. With a
  `needs_trips_grade`, only walks of that grade or a harder one count (a trip with no grade then
  does not).
- A member who has done fewer than `needs_trips` is refused with 409 when they sign up, whether they
  would have a place or wait. The `message` says how many walks are needed and how many they have.
- The leader or committee may know better: a sign-up made by an organiser, for themselves or for
  someone else, is not refused for this reason. A guest needs no walks.
- It is looked at only when someone signs up for a trip they are not booked on. Raising the number
  puts nobody off a trip or off its waiting list, someone waiting can still be given a place or
  accept one, and adding a guest to a booking is not refused for it.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `walks_missing`: how many more walks
  the caller would need, 0 when they have enough. It is the plain difference for organisers too.
- `GET /trips?for_me=1` leaves out the trips for which the caller's `walks_missing` is above 0 and
  that they are not booked on. It can be used together with `grade`, `series` and `past`.
- A register put right later counts at once: someone newly marked absent has one walk fewer.
- The export (`GET /export`) carries both details. An export made before this change must still load
  with `IMPORT_FILE`; its trips need none.
