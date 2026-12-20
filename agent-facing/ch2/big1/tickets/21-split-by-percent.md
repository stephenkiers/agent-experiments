# Change 21: a cost shared unevenly

Some costs are not for everyone: the taxi from the station was taken by three people, one of
whom went both ways.

- `POST /trips/{id}/costs` and `PATCH /trips/{id}/costs/{cost_id}` accept `split`: a list of
  `{"member_id", "percent"}`. Each percent is a whole number from 1 to 100, they add up to 100,
  no member is listed twice, and each member is going on the trip. A `PATCH` with `split: null`
  shares the cost the usual way again.
- Such a cost is shared only by those members, each owing their percent of it. A member's guest
  takes no part of it. Any penny left over goes to the first member in the list.
- A split that breaks any of the above is refused with 400 and a plain `message`.
- Each cost in `GET /trips/{id}/costs` has `split`, as given, or null. `GET /trips/{id}/settlement`
  and the mails sent when costs are settled reflect it.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; its costs are shared the usual way.

Example: a cost of 1000 pence split 70 and 30 is 700 and 300 pence.
