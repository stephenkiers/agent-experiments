# Change 79: the log shows what was refused

"I did put in her deposit!" It turned out that the service had said no, and nobody had read why.

- Until now, by the rule stated in Change 31, a call that was refused left nothing in `GET /log`.
- From now on, everywhere: when a call that Change 31 or a later one brought in is refused with 409,
  the log gains the entry that the call would have added if it had been accepted. This replaces that
  part of the old rule. A call that changes nothing and sends nothing without being refused still adds
  none.
- Each entry in `GET /log` has `refused`: the plain `message` that the caller was given, or null for
  something that was done. All entries made before this change, and those of the older calls, have
  null.
- `at`, `by`, `member`, `trip_id` and `own` are as they would have been. Where a call would have added
  an entry for each of several members, a refusal of the whole call adds one, with `member` null.
- This is what the club sees in the log from now on, for organisers and for members acting for
  themselves: a leader who could not be named; kit, a seat or a duty that could not be had; a car or
  its fuel that was refused; an answer that came too late; a deposit that could not be recorded; a
  register that was too early; a change to another trip that was not possible; a waiting list that had
  changed in the meantime; stars given too late; two entries that could not be merged or a former
  member who could not be forgotten; a group that could not all go; a place that could not be taken
  over.
- A call refused for any other reason than 409 leaves nothing: a bad value (400), somebody who may not
  do it (403), something that does not exist (404).
- `GET /log?refused=1` gives only the entries of refused calls and `refused=0` only the others, in the
  same order, also together with `trip_id`. Any other value is refused with 400 and a plain `message`.
- A refused call still changes nothing else and sends no mail.
- The export (`GET /export`) carries the new entries. An export made before this change must still
  load with `IMPORT_FILE`.
