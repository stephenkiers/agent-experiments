# Change 37: coming along, but not staying the night

Some people live down the road from the hut, or sleep in their van. We keep putting them in rooms.

- `POST /trips/{id}/signup` accepts `bed`, true or false; true is the default. False means that the
  booking, a guest included, needs no bed. Anything else is refused with 400 and a plain `message`.
- A booking that needs no bed takes a place on the trip like any other and shares meals and costs
  like any other. But as far as the trip's rooms are concerned, it is as if those people were not
  on the trip.
- Signing up again with `bed` changes it, for someone going or waiting, also after sign-ups have
  closed; once the trip has started it is refused with 409 and a plain `message`. Signing up again
  without it leaves it as it was.
- Going from true to false gives up the bed at once, for whoever is without one. Going from false to
  true gives them a bed if there is one, and from then on they are treated and told like anyone
  else who has just come onto the trip.
- People an organiser has asked to keep together are given their beds without waiting for one of
  them who needs none.
- Each entry in `going` and `waiting` on an organiser's `GET /trips/{id}`, and each entry in
  `GET /me/trips`, has `bed`. On the trip sheet, the line of someone who needs no bed ends in
  `no bed needed` instead of a room.
- The choice stays with the booking when a place comes free for someone waiting, and when a
  cancelled trip is restored.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; everyone in it needs a bed.
