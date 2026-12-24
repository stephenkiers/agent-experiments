# Change 22: rooms with a price

In some huts a bed in the dormitory costs less than one in a twin room, and each person pays for
their own.

- In `PUT /trips/{id}/rooms` each room may have `price`: the price of one bed for the trip, typed
  as for a cost amount, or null (the default) for no price. A bad price is refused with 400 and a
  plain `message`.
- An organiser's `GET /trips/{id}/cabins` shows `price_pence` on each room (null when none). A
  member sees `bed_price_pence`, the price of a bed in their own room, or null.
- `POST /trips/{id}/cabins/charge`, organisers only (members get 403), body `{"paid_by": <member
  id>}`, answers 200 with `{"cost_ids": [...]}`. It records, for each person going who has a room
  with a price, one cost described `Bed in <room>`, of the bed price times the beds their booking
  takes, paid by `paid_by` and split 100 percent to that member. Charging again replaces the bed
  costs from the last charge rather than adding to them.
- A missing or unknown `paid_by` is refused with 400; settled accounts with 409; each with a plain
  `message`.
- The export (`GET /export`) carries each room's price. An export made before this change must
  still load with `IMPORT_FILE`; its rooms have none.
