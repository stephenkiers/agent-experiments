# Change 3: my trips

Members want one place to see what they are booked on.

- `GET /me/trips`, any member. Answers 200 with `{"trips": [...]}`.
- It lists the trips the caller has a booking on that have not started and are not cancelled,
  soonest first.
- Each entry has `id`, `title`, `starts_at`, `meeting_point` and `status`, which is `going`,
  `waiting` or `offered`, as `me.status` is on `GET /trips/{id}`. An entry that is not `going`
  also has `position`, the caller's place in the waiting list, counted from 1.
