# Change 25: a few numbers for the committee

The committee asks the organisers the same questions every month.

- `GET /stats`, organisers only (members get 403). Answers 200 with:
  - `members`: how many members the club has now (removed members are not counted);
  - `upcoming_trips`: how many trips have not started and are not cancelled;
  - `places`: the places on those trips, added up;
  - `places_taken`: the places taken on those trips, added up, guests included (a booking with a
    guest takes two);
  - `waiting`: how many bookings are waiting on those trips.
