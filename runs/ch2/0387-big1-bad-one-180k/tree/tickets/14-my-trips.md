# Change 14: my trips

Members want one place to see what they are booked on.

- `GET /me/trips`, any member. Answers 200 with `{"trips": [...]}`.
- It lists the trips the caller has a booking on that have not started and are not cancelled,
  soonest first.
- Each entry has `id`, `title`, `starts_at`, `meeting_point` and `status`: `going` when they have
  a place, `offered` when a free place is on offer for them to accept (`POST /trips/{id}/accept`),
  otherwise `waiting`. This is the same as `me.status` on `GET /trips/{id}`. An entry that is not
  `going` also has `position`, the caller's place in the waiting list, counted from 1.
