# Change 73: I am away then

People go on holiday, forget they are on a waiting list, and get the place while they are in Spain.

- `PUT /me/away` with `{"away": [{"from": "2027-05-01", "to": "2027-05-14"}]}` sets the caller's times
  away and replaces those they had; an empty list takes them all away. Both dates are included. There
  may be up to 20, and they may overlap. A date that is not one, or a `to` before its `from`, is
  refused with 400 and a plain `message`, and nothing is changed.
- `PUT /members/{id}/away` does the same for another member, organisers only (members get 403). A
  member who does not exist or has been removed answers 404.
- `GET /me` has `away`: those that are not over yet, by `from` and then by `to`.
- A trip falls in a member's time away when it has at least one day in common with it, by that
  member's calendar.
- A member cannot sign up for such a trip, not even to wait: 409 and a plain `message` with the two
  dates. An organiser who signs up somebody else is not refused for it, and nor is accepting a place.
- Someone waiting for such a trip keeps their position, but a place that comes free passes them by:
  they are not moved up and not offered it. A place already on offer to them or held for them stays
  so. As soon as the trip no longer falls in their time away, they are in line again, and a place that
  is free then goes to the first in line as usual.
- Nobody who is going loses their place. The answer to both calls has `going`: the trips to come, not
  cancelled, on which the member is going and which fall in their time away, each `{"id", "title"}`,
  soonest first.
- Every trip returned by `GET /trips` and `GET /trips/{id}`, and each entry in `GET /me/trips`, has
  `away`: whether it falls in the caller's time away. `GET /trips?for_me=1` leaves such trips out too,
  unless the caller is booked on them.
- An organiser's `GET /trips/{id}/waiting` has `away` on each entry. Other members are not told.
- When two entries for one person are merged, the one who stays has the times of both. When a former
  member is forgotten, theirs go.
- The export (`GET /export`) carries them. An export made before this change must still load with
  `IMPORT_FILE`; nobody in it is away.
