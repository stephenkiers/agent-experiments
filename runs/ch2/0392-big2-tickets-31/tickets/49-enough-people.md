# Change 49: enough people to go ahead

The coach needs twelve. We want to know in time, not at the car park.

- A trip has three new details, set with `POST /trips` and `PATCH /trips/{id}`: `needs_at_least`, a
  whole number, 1 or more, or null (the default); `decide_by`, a date `YYYY-MM-DD` or null (the
  default); and `cancel_if_short`, true or false (the default). A bad value is refused with 400 and
  a plain `message`. Every trip returned by `GET /trips` and `GET /trips/{id}` has all three.
- They also have `short_by`, and so has each entry in `GET /me/trips`: how many more people are
  needed, 0 when there are enough, null with no `needs_at_least`. People going count, their guests
  included; people waiting do not.
- When the day `decide_by` is over in the club's time zone, whoever looks, and the trip is short, its
  contacts get a mail of kind `too_few` naming the trip, with the lines `Going: N` and `Needed: N`.
- With `cancel_if_short`, the trip is also cancelled at that moment, just as if an organiser had
  cancelled it, and the `too_few` mail has the further line `The trip has been cancelled.` No
  organiser did it, so `GET /log` has no entry for it.
- This happens once for a trip. If enough people are going at that moment, nothing is sent, and
  nothing is sent later either if some then drop out. Setting another `decide_by` starts afresh; so
  a trip cancelled in this way and then restored stays on, unless it is given a new date.
- A `decide_by` that is already over when it is set takes effect at once. One of the two without the
  other, a trip that is already cancelled, or one that has started before the day is over: nothing
  happens. For a trip that is cancelled when the day ends and restored later, it is decided when it
  is restored.
- The export (`GET /export`) carries all this, and whether it has been decided. An export made before
  this change must still load with `IMPORT_FILE`; its trips need no particular number.
