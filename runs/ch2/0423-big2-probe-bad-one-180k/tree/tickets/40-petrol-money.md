# Change 40: petrol money

Drivers pay for the petrol and are too polite to ask for it.

- A new setting in `DATA_DIR/config.json`: `mileage_rate`, what a mile costs in the club's money, a
  number above 0 such as 0.45, or null (the default) for none. Any other value stops the server from
  starting with one plain line.
- `POST /trips/{id}/cars/{car_id}/fuel`, for the car's driver or an organiser (anyone else gets 403),
  takes either `{"amount": ...}`, typed as for a cost, or `{"miles": ...}`, a number above 0 with at
  most one figure after the point. Miles are charged at the club's mileage rate. Answers 200 with
  `{"cost_id": N}`.
- It records a cost described `Fuel`, category `travel`, paid by the driver whoever makes the call,
  and shared by the driver and the riders the car has at that moment, as a cost with `shared_by` is:
  the driver first in that list, then the riders in the order they took their seats. A car with no
  riders is paid for by the driver alone.
- Doing it again for the same car changes that same cost (same `cost_id`): the new amount, and the
  people in the car now. Until then, somebody getting in or out changes nothing. If the cost has
  been deleted, a new one is made.
- Refused with 400: both or neither of `amount` and `miles`, a value that is not valid, miles that
  come to less than a penny, and miles when the club has no rate. Refused with 409: settled
  accounts. Each has a plain `message`, and nothing is recorded. A trip or car that does not exist
  answers 404. It works before, during and after the trip.
- Each car in `GET /trips/{id}/cars` has `fuel_cost_id`, or null when there is no such cost, or no
  longer.
- Taking the car away leaves the cost where it is.
- The cost shows in the trip's costs, in the record of cost changes and in the settlement like any
  other. A change of the rate later changes no cost already recorded.
- The export (`GET /export`) carries all this. An export made before this change must still load with
  `IMPORT_FILE`.
