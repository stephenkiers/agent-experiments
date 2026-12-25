# Change 33: how hard and how long a walk is

People turn up for a stroll and find themselves on a ridge.

- A trip has an optional `grade`, one of `easy`, `moderate` and `hard`, and an optional
  `distance_km`, a number above 0 and up to 100 with at most one figure after the point. Both are
  null unless set.
- `POST /trips` and `PATCH /trips/{id}` accept them; null clears. Any other value, a number written
  as text included, is refused with 400 and a plain `message`, and nothing is changed. Changing
  them sends no mail.
- Every trip returned by `GET /trips` and `GET /trips/{id}`, and each entry in `GET /me/trips`, has
  both.
- `GET /trips?grade=hard` lists only the trips of that grade, in the usual order; a trip with no
  grade is in none of these lists. It can be used together with `past=1` (which adds the trips that
  have started). A word that is not a grade is refused with 400.
- The `reminder` mail for a trip that has either one gains a line `Walk: ` followed by the grade and
  the distance, such as `Walk: hard, 14.5 km`, or by the only one that is set, such as
  `Walk: easy` or `Walk: 12 km`. A whole number of kilometres is written without a point. For a trip
  with neither, the mail reads as today.
- From now on, everywhere: a new detail that is set on a trip with `POST /trips` or
  `PATCH /trips/{id}` comes along when the trip is copied (`POST /trips/{id}/copy`), whether or not
  the copy asks `with` anything. Two sorts never come along, and the copy starts with none set: a
  detail that is itself a date or a time, and one that names a member. What people have done on the
  trip that is copied never comes along either.
- The export (`GET /export`) carries both. An export made before this change must still load with
  `IMPORT_FILE`; its trips have neither.
