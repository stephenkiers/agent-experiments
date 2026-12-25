# Change 88: which day suits you?

We settle the date of the club dinner walk with forty emails.

- `POST /polls`, organisers only (members get 403), with
  `{"title", "options": [<time>, ...], "closes_on"}` answers 201 with `{"id": N}`. There are 2 to 10
  options, different times, all in the future. `closes_on` is a date `YYYY-MM-DD`: the last day for
  answering. A bad value is refused with 400. Nobody is mailed.
- `PUT /polls/{id}/votes` with `{"votes": {"1": "yes", "2": "maybe", "3": null}}`, any member, answers
  200. Options are numbered from 1 in the order given. An answer is `yes`, `maybe`, `no`, or null for
  none; options not mentioned keep theirs. An unknown option or answer is refused with 400 and nothing
  is kept. After the last day, or once a trip was made of it, answers are refused with 409.
- `GET /polls`, any member, answers 200 with `{"polls": [...]}`, the newest first. Each has `id`,
  `title`, `closes_on`, `closed` (whether the caller can no longer answer), `trip_id` (null until
  there is a trip) and `options`: `[{"id", "starts_at", "yes", "maybe", "no", "mine"}]`, three numbers
  of members and the caller's own answer or null. For organisers each option also has `yes_from`:
  `[{"member_id", "name"}]`, in the order in which they said yes. Changing to another answer and back
  to yes puts them last.
- `POST /polls/{id}/trip`, organisers only, with `{"option": 2, "places": 12}` makes the trip, before
  the last day too. It accepts whatever `POST /trips` does except `starts_at` and `repeat` (400);
  without a `title` the trip has the poll's.
- Everyone in its `yes_from` is then signed up, in that order, each as if an organiser had done it for
  them, and gets the same mail; the caller too, if they said yes, but without a mail. It answers 201
  with `{"id": <the trip>, "booked": [<member id>, ...], "left_out": [{"member_id", "message"}]}`:
  `booked` are those going or waiting, `left_out` those a sign-up was refused for, and why.
- Refused with 409: a second trip from the same poll. Refused with 400: an option the poll does not
  have, or one whose time has passed. If the trip is deleted later, `trip_id` is null again, but the
  poll stays closed and no second trip can be made from it.
- `DELETE /polls/{id}`, organisers only, takes the poll away: 200. A trip made from it stays. A poll
  that does not exist answers 404 to every call. Each refusal has a plain `message`.
- Somebody who has left the club counts in no poll. When two entries for one person are merged, an
  answer of the one who stays counts before one of the double's.
- `GET /log` has an entry for the trip and one for each member signed up.
- The export (`GET /export`) carries the polls. An export made before this change must still load with
  `IMPORT_FILE`; it has none.
