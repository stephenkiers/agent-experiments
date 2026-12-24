# Change 3: keep the room plan to ourselves until it is ready

While organisers shuffle people between rooms, members get a mail at every move. Organisers want
to finish the plan first and tell people once.

- `POST /trips/{id}/cabins/hold` and `POST /trips/{id}/cabins/release`, organisers only (members
  get 403), each answer 200. A trip that does not exist answers 404. Holding a trip that is held,
  or releasing one that is not, changes nothing.
- `GET /trips/{id}/cabins` has `held`, true or false, for organisers and members alike. While a
  trip is held, a member sees `{"room": null, "mates": [], "held": true}`, and no mail of kind
  `room` (your room) or `roomchanged` (you were moved) is sent for that trip. Organisers see the
  plan as usual.
- On release, each person going who has a room gets the one mail that brings them up to date:
  `room` if they were never told a room, `roomchanged` if their room is not the one they were
  last told, nothing if it is the same. Nobody gets a mail for the moves in between.
- From now on, everywhere: a member who is only on a trip's waiting list is never sent mail about
  that trip's rooms or meals, unless they are one of the trip's contacts (the organisers in its
  `contacts` list).
- The export (`GET /export`) carries whether a trip's rooms are held. An export made before this
  change must still load with `IMPORT_FILE`, with nothing held.
