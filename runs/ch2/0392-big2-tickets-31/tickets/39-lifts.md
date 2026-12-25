# Change 39: lifts to the start

- `POST /trips/{id}/cars` with `{"seats", "from", "leaves_at"}`, for someone going on the trip,
  offers a lift and answers 201 with `{"id": N}`. `seats` is a whole number from 1 to 8: the seats
  for others, the driver and the driver's own guest not counted. `from` is one line of 1 to 200
  characters. `leaves_at` is a time, not after the trip's start. A bad value is refused with 400.
- `POST /trips/{id}/cars/{car_id}/ride` with `{}` takes a seat, or two for someone with a guest;
  with `{"ride": false}` it gives up what they have. Answers 200. Asking again changes nothing,
  except that someone who has since added a guest gets the second seat, or 409 if there is none (they
  keep the first). Giving up a seat they do not have changes nothing.
- Refused with 409: a caller who is not going, a trip that is cancelled or has started, a second car
  from the same driver, too few seats free, and a seat for someone who is driving on that trip or
  already has a seat in another of its cars. A rider who offers a car must give up their seat first
  (409). Each refusal has a plain `message`. A trip or car that does not exist answers 404.
- `DELETE /trips/{id}/cars/{car_id}`, for its driver or an organiser (anyone else gets 403), takes
  the car away and answers 200. A driver who stops going takes their car with them.
- `GET /trips/{id}/cars`, for organisers and people going (anyone else gets 403), answers 200 with
  `{"cars": [{"id", "driver_id", "driver_name", "from", "leaves_at", "seats", "free", "riders":
  [{"member_id", "name", "seats"}]}]}`, cars and riders in the order they were added.
- Mails: `car_rider` to the driver each time a rider takes or gives up a seat, or loses it by no
  longer going, naming the rider and the trip; `car_gone` to each rider when their car is taken
  away for any reason, naming the trip, where it was to leave from and when. Cancelling the trip
  takes no car away and sends neither.
- When an organiser moves the trip's start, each car's `leaves_at` moves by as much, with no mail
  beyond the one the change already sends.
- The export (`GET /export`) carries the cars and riders. An export made before this change must
  still load with `IMPORT_FILE`; its trips have none. A copy of a trip has none either.
