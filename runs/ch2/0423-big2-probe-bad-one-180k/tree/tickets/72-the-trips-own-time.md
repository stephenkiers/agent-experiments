# Change 72: the trip's own time zone

The Kyrgyz trip meets at 9 in Bishkek. Members in London have been told 4, and one of them wrote "4"
on the hut's form.

- A trip may have a `timezone`, a name such as `Asia/Bishkek`, or null (the default). `POST /trips`
  and `PATCH /trips/{id}` accept it; a name that is not a known time zone, or a value that is neither
  text nor null, is refused with 400 and a plain `message`. Setting or clearing it sends no mail.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `timezone` and `local_start`: the date
  and time it starts, such as `2027-05-03 09:00`, by the clock in the trip's own time zone or, when it
  has none, where the reader is. `starts_at` stays in UTC, as everywhere.
- As soon as a trip has a time zone, its date is the date there, for everybody and for everything the
  club does with it, in place of the date where the member or the club is. The same goes for each of
  its days when it lasts more than one.
- Whatever writes out for a reader the time it starts, or the time a car leaves for it, writes it by
  the clock there, followed by the zone in brackets, whether or not the reader has a time zone.
- A trip that is repeated starts at the same time by the clock there.
- Only the trip's date and clock change. An hour, a midnight or the end of a day is still the one it
  always was: where the member is, or in the club's time zone, as each was laid down. What was sent
  already is not sent again.
- For a trip without a time zone everything is as before.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; its trips have none.

Example: a trip at 2027-05-03T03:00:00Z with the time zone `Asia/Bishkek` is on 3 May for everyone.
With the usual settings a member in Roatan is reminded at 9 o'clock their time on 1 May,
2027-05-01T15:00:00Z, and reads "Monday 3 May 2027 at 09:00 (Asia/Bishkek)". Before, their trip was on
2 May and they were reminded a day earlier.
