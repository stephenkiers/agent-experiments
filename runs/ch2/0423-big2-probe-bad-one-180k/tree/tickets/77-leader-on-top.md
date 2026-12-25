# Change 77: the leader does not take up a place

"Twelve places" means twelve and the leader, we always say. The service says eleven and the leader.

- A trip has `leader_extra`, true or false (the default). `POST /trips` and `PATCH /trips/{id}` accept
  it; anything else is refused with 400 and a plain `message`. Every trip returned by `GET /trips` and
  `GET /trips/{id}` has it.
- On a trip where it is true, the leader is going but takes none of the trip's places. That is now
  what a place taken means on such a trip: one taken by anybody going other than the leader. A guest
  of the leader takes a place like any other guest.
- The leader is still one of the people going, in every way in which people and not places are
  counted.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `people_going`: how many people are
  going, the leader and all guests included, whatever `leader_extra` is.
- It holds from the moment that there is a leader and `leader_extra` is true, whichever comes last. A
  place that comes free by it is passed on at once, as usual.
- When somebody stops leading and still goes, or `leader_extra` is set back to false, they take a
  place like anyone else. This is never refused, and nobody loses a place by it, even if more places
  are then taken than the trip has. No place is free until enough people have dropped out.
- When one leader follows another, the new one's place comes free and the old one takes one, in one
  go, so nobody moves up in between.
- With no leader it makes no difference.
- To be named as the leader a person must have a place first, as before. Somebody still waiting cannot
  be made the leader to get round it.
- Setting it sends no mail besides those that go to people who get a place through it.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; on its trips the leader takes a place.

Example: a trip of 2 places, Ann (the leader) and Bo going, Cy waiting. When `leader_extra` is set to
true, Cy moves up; `places_taken` is 2 and `people_going` is 3. If Ann then stops leading and stays
on, `places_taken` is 3 and `places_free` is 0.
