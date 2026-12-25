# Change 75: give my place to a friend

"I cannot come, but my sister would love to." We do that by email, and it goes wrong.

- `POST /trips/{id}/give` with `{"to": "<email address>"}`, for somebody going on the trip, offers the
  caller's own place to another member. It answers 200 with `{}`, and exactly the same when the
  address belongs to nobody, or to somebody who could not take it: nobody learns who is in the club.
- If it belongs to a member who is not going on the trip, that member gets a mail of kind
  `place_given` naming the giver and the trip. Until they take it nothing changes. One place can be
  offered to one person at a time: offering it to another takes it back from the first, and
  `{"to": null}` takes it back. Neither of these is mailed. Offering it again to the same person
  changes nothing.
- Refused with 409: a caller who is not going, and a trip that is cancelled or has started. Refused
  with 400: a `to` that is missing or neither text nor null, and the caller's own address. Each has a
  plain `message`. A trip that does not exist answers 404.
- `POST /trips/{id}/take` with `{}` takes a place that is on offer to the caller, and answers 200 with
  `{"status": "going"}`. They then go in the giver's stead, at the giver's place in the sign-up order,
  and the giver is no longer going. If they were on the waiting list, they leave it. If places are on
  offer from several people, the oldest offer is taken.
- They come without a guest, even one they were waiting with. A guest of the giver goes when the giver
  does, and that second place is passed on like any other that comes free.
- `take` is refused with 409 and a plain `message` when there is no such offer, when the trip is
  cancelled or has started, and for whatever would refuse the caller if they signed up for the trip
  themselves, except that it is full, that its waiting list is full, or that sign-ups have closed in
  any way. The offer then stands.
- An offer ends when the giver is no longer going, when the trip is cancelled, and when the person it
  was made to gets a place in some other way.
- The giver gets one mail of kind `place_taken_over`, naming who has taken it and the trip, and no
  `dropped` mail.
- Whatever the hour, the giver does not count as a late drop-out: the costs are shared by those who
  go. A deposit recorded for the giver stays recorded for the giver.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `offered_by`: the name of the member
  whose place the caller would take, or null.
- The export (`GET /export`) carries open offers. An export made before this change must still load
  with `IMPORT_FILE`; it has none.
