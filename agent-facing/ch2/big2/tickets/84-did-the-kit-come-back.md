# Change 84: did the kit come back?

We bring twelve helmets and take home ten.

- `POST /trips/{id}/kit/returned` with `{"member_id", "name", "count"}`, for organisers and the trip's
  leader (other members get 403), sets how many of an item one person has brought back. Answers 200.
  It can be put right by doing it again. Capitals in the name do not matter.
- `POST /trips/{id}/kit/lost`, organisers only, with
  `{"member_id", "name", "count", "price", "paid_by"}` says that so many of an item will not come
  back. `price`, for one of them, is typed as for a cost. It records a cost described
  `Lost: <name of the item>`, category `other`, of the price times the count, paid by the member in
  `paid_by` and owed wholly by the one who lost it. Answers 200 with `{"cost_id": N}`. Each call
  records a cost of its own. Deleting the cost later does not make the item come back.
- Both are refused with 409 before the trip has started, on a cancelled trip, and when what is brought
  back and lost would be more than the person has of the item. `lost` is refused with 409 too when the
  accounts are settled. A bad `count` or `price`, or a `paid_by` that is missing or not a member, is
  refused with 400. For `returned` the count is a whole number, 0 or more; for `lost`, 1 or more. A
  trip, a member or an item that does not exist answers 404. Each has a plain `message`.
- What somebody has taken, less what is brought back or lost, is out. Before the trip starts nothing
  is out. In `GET /trips/{id}/kit` each entry in `taken_by` has `returned`, `lost` and `out`. `free`
  and `count` do not change by any of this.
- `GET /kit/out`, organisers only (members get 403), answers 200 with `{"out": [{"trip_id", "title",
  "member_id", "name", "item", "count"}]}`: everything still out on all trips, by the start of the
  trip, then in sign-up order, then in the order of the trip's list. People who have left the club
  since are in it.
- A new setting in `DATA_DIR/config.json`: `kit_back_days`, a whole number from 1 to 60, or null (the
  default), which sends nothing. Any other value stops the server from starting with one plain line.
  When it is set, a member who still has something out when that many days after the last day of the
  trip are over gets one mail of kind `kit_late`, naming the trip, with a line for each item such as
  `helmet: 2`. It is sent once for a trip.
- A former member with something out cannot be forgotten: 409 and a plain `message`.
- The export (`GET /export`) carries what came back and what was lost. An export made before this
  change must still load with `IMPORT_FILE`; on its trips nothing has been brought back yet.
