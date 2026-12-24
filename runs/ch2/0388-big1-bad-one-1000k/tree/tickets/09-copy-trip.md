# Change 9: copy a trip

Many walks repeat. Organisers want to set up the next one from the last one.

- `POST /trips/{id}/copy`, organisers only (members get 403), body `{"starts_at": "<time>"}`.
  Answers 201 with `{"id": <the new trip>}`.
- The new trip has the same title, places, meeting point and contacts (`contacts`) as the one
  copied, and the given start time. Nobody is booked on it. It is not cancelled, even when the
  one copied is.
- A missing start time, or one that is not in the future, is refused with 400 and a plain
  `message`. Copying a trip that does not exist answers 404.
