# Change 36: club kit to borrow

The club brings helmets and ice axes to some trips. People ask for them by email and we lose count.

- A trip has a `kit`: a list of `{"name", "count"}`, empty unless set. `POST /trips` and
  `PATCH /trips/{id}` accept it and replace the whole list. A name is one line of 1 to 60
  characters, no name is there twice (capitals and spaces at either end do not make it different),
  and a count is a whole number, 1 or more; otherwise 400. A `PATCH` that would leave less of an
  item than people have taken, or drop an item somebody has, is refused with 409 and changes
  nothing. Each has a plain `message`.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `kit`, each entry with `name`,
  `count` and `free` (what nobody has taken).
- `POST /trips/{id}/kit/take` with `{"name", "count"}` sets how many of an item the caller has; 0
  gives it back. Answers 200. One person may have one of each item, or two with a guest; more is
  refused with 409, and so is more than there is, a caller who is not going, or a trip that is
  cancelled or has started. A count that is not a whole number of 0 or more is refused with 400. An
  item the trip does not have answers 404. An organiser may add `member_id` to do it for someone
  else; a member who names someone else gets 403.
- `GET /trips/{id}/kit`, for organisers and people going (anyone else gets 403), answers 200 with
  `{"kit": [{"name", "count", "free", "mine"}]}`, `mine` being how many the caller has. For
  organisers each entry also has `taken_by`: `[{"member_id", "name", "count"}]` in sign-up order.
- From now on, everywhere: when someone stops being one of the people going on a trip, however that
  comes about, whatever they had taken or been given on that trip besides their place is free
  again at once, their guest's part included. Cancelling a trip is not that: everything stays as it
  was, and a restored trip has it all back, except what belonged to someone who has since left the
  club.
- The trip sheet of a trip that has kit gains a last line, `Kit: ` and what has been taken, in the
  order of the trip's list, such as `Kit: helmet 3, ice axe 1`, or `Kit: none`.
- The export (`GET /export`) carries the kit and who has what. An export made before this change must
  still load with `IMPORT_FILE`; its trips have no kit.
