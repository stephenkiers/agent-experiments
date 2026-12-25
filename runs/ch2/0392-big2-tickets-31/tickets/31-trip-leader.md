# Change 31: a leader for each trip

Many of our leaders are ordinary members, not organisers. The club should know who leads a walk.

- `PUT /trips/{id}/leader`, organisers only (members get 403), body `{"member_id": <id>}` or
  `{"member_id": null}` for no leader. Answers 200. The leader must be going on the trip: anyone
  else is refused with 409, and so is any change on a trip that is cancelled or has started. A
  body without `member_id`, or with something that is neither a whole number nor null, is refused
  with 400. Each has a plain `message`. A trip that does not exist answers 404.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `leader_id` and `leader_name`,
  both null when there is no leader. A member who leads reads their own name in full.
- A new leader gets a mail of kind `leader_named` naming the trip. Naming the person who already
  leads changes nothing and sends nothing, and an organiser who names themselves gets no mail. The
  one who led before is not told.
- A leader who stops going on the trip stops leading it at once, and the trip's contacts get a mail
  of kind `leader_gone` naming that person and the trip. A cancelled trip keeps its leader, and has
  the same one when it is restored.
- `GET /trips/{id}/sheet`, until now for organisers only, also answers the trip's leader. A leader
  who is not an organiser reads their own name in full and the other members' in the form members
  see; and while the trip's rooms are held, every line ends in `no room`.
- From now on, everywhere: when an organiser uses a call that this ticket or a later one adds, to do
  something for the club or to another member, and it changes something or sends a mail, `GET /log`
  gains one entry like those already there: `at`, `by` (the organiser's email), `action` (a few
  words), `member` (the email of the member it was done to, or null when it is not about one
  member) and `trip_id` (or null). A call that is refused, or that changes nothing and sends
  nothing, adds none; nor does something any member may do for themselves. For this call `member`
  is the new leader or, when the leader is cleared, the one who led.
- The export (`GET /export`) carries the leader. An export made before this change must still load
  with `IMPORT_FILE`; its trips have no leader.
