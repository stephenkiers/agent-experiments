# Change 62: the day booking opens

The hut weekend is full before half the club has read about it.

- A trip has an optional `opens_on`, a date `YYYY-MM-DD` or null (the default): the first day on which
  members can sign up. `POST /trips` and `PATCH /trips/{id}` accept it; anything else is refused with
  400 and a plain `message`. Setting or changing it sends no mail.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `opens_on`, and `signup_opens_at`: the
  time (UTC, written like other times) from which the caller's sign-up is no longer refused for this
  reason, or null when the trip has no `opens_on`. It is given also when it is in the past.
- Before that, a member who signs up is refused with 409 and a plain `message` that names the day,
  whether they would have a place or wait. So is an organiser who signs up for themselves, unless they
  send `use_kept`. An organiser who signs up somebody else is not refused for it.
- Nobody who is already going or waiting is touched by it. They can change their booking, guest
  included, and somebody waiting still moves up or accepts a place.
- The times at which sign-ups close still hold. If they close before the day comes, no member can sign
  up by themselves.
- `POST /trips/{id}/watch` with `{}` asks to be told, and with `{"watch": false}` no longer asks.
  Answers 200; doing either twice changes nothing. Any member may, unless they have a booking on the
  trip, the trip is cancelled or has started, or it is already open to them: 409 and a plain
  `message`. Taking the request back is never refused with 409. A `watch` that is not true or false is
  refused with 400, and a trip that does not exist answers 404.
- When the trip opens for a member who asked, they get one mail of kind `signups_open`, naming the
  trip, and the request is over. If the day is changed first, the new day counts; if it is cleared, or
  changed to one that has come already, they are told at once. Somebody who has a booking by then is
  not told and their request is over. A cancelled or started trip tells nobody; if it is restored
  after the day, they are told then.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `watching`: whether the caller has
  such a request.
- The export (`GET /export`) carries the day and the requests. An export made before this change must
  still load with `IMPORT_FILE`; its trips have been open all along.
