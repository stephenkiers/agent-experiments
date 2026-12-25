# Change 65: what members do is in the log too

Two helmets moved from Ann to Bo and nobody could say when, because they did it themselves.

- Until now, by the rule stated in Change 31, `GET /log` tells only what an organiser did for the club
  or to another member. What somebody did for themselves with those newer calls was left out, and so
  was what a leader who is not an organiser did.
- From now on, everywhere: a call that Change 31 or a later one brought in adds one entry whoever
  makes it and whoever it is for, when it changes something or sends a mail. This replaces the old
  rule. What is still not there is a call that is refused, and one that changes nothing and sends
  nothing.
- This is what the club sees in the log from now on, beside what was there before: a member setting or
  taking away their own emergency contact, taking or giving back kit, offering a lift, getting in or
  out of a car or taking their own car away, putting in the fuel, answering a trip's questions,
  changing to another trip, putting themselves down for a duty or taking themselves off, giving stars,
  asking to be told when a trip opens, and taking their own guest off; and a leader's messages and
  register.
- In such an entry `by` is the email of whoever made the call, member or organiser, and `member` is
  the email of the member it was done to, which is the same one when they did it for themselves. It is
  null, as before, for something that is not about one member, such as a message or a register. For
  the fuel it is the driver, whoever puts it in.
- Each entry in `GET /log` now also has `own`: true when `by` did it for themselves, otherwise false.
  Entries made before this change, and those of the older calls, have false.
- An entry says what sort of thing was done and never what was in it: no answer, no stars or comment,
  no text of a message, no name or number of an emergency contact.
- `GET /log?trip_id=N` gives only the entries about that trip, in the same order. A number that no
  entry has gives an empty list, and something that is not a number is refused with 400 and a plain
  `message`. The log is still for organisers only.
- The export (`GET /export`) carries the new entries. An export made before this change must still
  load with `IMPORT_FILE`.
