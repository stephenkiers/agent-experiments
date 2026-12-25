# Change 47: keep a few places back

We like to keep two places up our sleeve for the leader's friends or a member with a hard year.

- A trip has `places_kept`, a whole number, 0 or more; 0 is the default. `POST /trips` and
  `PATCH /trips/{id}` accept it. Anything else, or a call that would leave more places kept than the
  trip has `places`, is refused with 400 and a plain `message`, and changes nothing.
- A place that is kept is one of the trip's places, but it is not a free place, for anybody or for
  any purpose, until an organiser lowers the number or gives it to someone as below.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `places_kept` and `places_free`: the
  places neither taken nor kept, never less than 0. `places` and `places_taken` mean what they
  always did.
- Lowering the number sets places free, which are then passed on as when places are added to the
  trip. Raising it takes nobody's place away, even when more are then taken and kept than there are.
- An organiser signing someone up (`POST /trips/{id}/signup`, with or without `member_id`) may add
  `use_kept: true`. The person then goes straight onto the trip, ahead of anyone waiting, in a place
  that was kept, two with a guest, and `places_kept` goes down by as many. Someone who was waiting
  leaves the waiting list for it, with the guest they are bringing. For someone already going it
  changes nothing.
- With `use_kept`, too few places kept is refused with 409, and the person's booking, if any, stays
  as it was. A member who is not an organiser gets 403 for sending it, a value that is not true or
  false 400. Everything else that refuses a sign-up still does. The person is told as whenever an
  organiser signs them up.
- When someone who was given such a place drops out, it is an ordinary place that has come free.
- The export (`GET /export`) carries the number. An export made before this change must still load
  with `IMPORT_FILE`; its trips keep none back.
