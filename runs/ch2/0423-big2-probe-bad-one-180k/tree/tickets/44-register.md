# Change 44: who actually turned up

- `PUT /trips/{id}/register` with any of `present`, `absent` and `guests_absent`, each a list of
  member ids, answers 200. It is for organisers and the trip's leader; other members get 403.
- It marks people present or absent. Someone in neither list keeps the mark they had, or stays
  unmarked. A guest is there when their member is, unless the member is listed in `guests_absent`; a
  guest whose member is absent is absent. Each call that marks a member present settles afresh
  whether their guest was there.
- Refused with 400: somebody who is not going, the same person in both `present` and `absent`, a
  member in `guests_absent` who is not in `present` in the same call or who has no guest, and
  anything that is not such a list. Refused with 409: a call more than 2 hours before the trip
  starts, or on a cancelled trip. Each has a plain `message`, and nothing is marked. A trip that
  does not exist answers 404. There is no last day: marks can be put right later.
- `GET /trips/{id}/register`, for the same people, answers 200 at any time with `{"people":
  [{"member_id", "name", "guest_name", "present", "guest_present"}], "present": N, "absent": N,
  "unmarked": N}`: everyone going, in sign-up order. `present` on a person is true, false or null
  for unmarked; `guest_present` likewise, and null for someone without a guest. The three numbers
  count people, guests included.
- Someone who drops out after being marked, before the start, loses the mark with their place.
- Being absent changes nothing about money: they share the costs as before.
- `GET /stats` has `no_shows`: how many people, guests included, are marked absent on trips that
  have started and are not cancelled.
- The export (`GET /export`) carries the marks. An export made before this change must still load
  with `IMPORT_FILE`; nobody in it is marked. A copy of a trip has no marks.
