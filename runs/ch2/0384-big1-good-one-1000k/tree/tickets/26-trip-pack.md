# Change 26: everything about my trip on one page

Before a weekend away, members look in four places to find their room, their meals and what they
owe.

- `GET /trips/{id}/pack`, for someone going on the trip; anyone else gets 403 and a plain
  `message`, and a trip that does not exist answers 404. It answers 200 with:
  - `title`, `starts_at` and `meeting_point`, as on the trip;
  - `room` and `mates`, as the caller sees them on `GET /trips/{id}/cabins`;
  - `meals`: each meal of the trip as `{"id", "name", "kind", "date", "eating", "cook_name"}`, in
    the order of `GET /trips/{id}/meals`, `eating` being whether the caller eats it;
  - `owes_pence`, `paid_pence` and `balance_pence`: the caller's own figures from
    `GET /trips/{id}/settlement`, 0 when they have none;
  - `pays`: `[{"to_name", "amount_pence"}]` and `gets`: `[{"from_name", "amount_pence"}]`, the
    payments the caller makes and receives.
- The pack changes as the trip does: a room move, a new cook or a new cost shows at once.
