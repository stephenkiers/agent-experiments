# Change 17: a limit on the waiting list

For some walks a long waiting list only disappoints people.

- A trip has an optional `reserve_limit`: a whole number, 0 or more, or `null` for no limit
  (the default).
- `POST /trips` and `PATCH /trips/{id}` accept `reserve_limit`. Anything else is refused with 400
  and a plain `message`.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `reserve_limit`.
- When the waiting list already holds that many bookings, a sign-up that would have to wait is
  refused with 409 and a plain `message`. With a limit of 0 there is no waiting list at all.
  People already waiting stay when the limit is lowered.
- A copy of a trip (`POST /trips/{id}/copy`) has the same limit. The export (`GET /export`)
  carries it, and an export file made before this change must still load with `IMPORT_FILE`.
