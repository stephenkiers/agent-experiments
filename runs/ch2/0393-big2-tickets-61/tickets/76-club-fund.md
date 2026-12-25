# Change 76: a little for the club fund

Every trip pays something towards ropes and maps, and the treasurer works it out on an envelope.

- `POST /trips/{id}/fund`, organisers only (members get 403), with
  `{"percent": 5, "held_by": <member id>}` records a cost described `Club fund`, category `other`,
  paid by the member in `held_by` and shared in the usual way. Its amount is that percent of all the
  other costs of the trip added up. Answers 200 with `{"cost_id": N, "amount_pence": N}`.
- `percent` is a number above 0 and up to 100, with at most one figure after the point. `leave_out`
  may be added: a list of categories (`travel`, `food`, `beds`, `other`) whose costs are not counted.
  Costs without a category are always counted.
- A new setting in `DATA_DIR/config.json`: `fund_percent`, a number like `percent`, or null (the
  default). Any other value stops the server from starting with one plain line. It is used when the
  call gives no `percent`.
- Doing it again changes that same cost (same `cost_id`): the percent, who holds it and the costs as
  they are now. In between, a cost that is added, changed or deleted does not change it. If it has
  been deleted, a new one is made. The fund itself is never part of what the percent is taken of.
- Refused with 400: no `percent` when the club has none set, a bad `percent` or `leave_out`, and a
  `held_by` that is missing or not a member. Refused with 409: settled accounts, and a percent that
  comes to less than a penny, as it does when there are no costs. Each has a plain `message`, and
  nothing is recorded. A trip that does not exist answers 404. It works before, during and after the
  trip.
- Each cost in `GET /trips/{id}/costs` has `fund_percent`: the percent it was worked out with, or null
  for every other cost. Somebody who changes its amount by hand makes an ordinary cost of it: its
  `fund_percent` is null, and the next call makes a new one.
- `GET /accounts` has `fund_pence`, and so has each trip in it: what these costs come to, 0 when there
  are none.
- The cost shows in the record of cost changes and in the settlement like any other.
- The export (`GET /export`) carries all this. An export made before this change must still load with
  `IMPORT_FILE`; it has no such costs.

Example: costs of 10000 for the hut (category `beds`) and 4000 for food, at 5 percent, make a fund of
700 pence, or of 200 pence with `"leave_out": ["beds"]`.
