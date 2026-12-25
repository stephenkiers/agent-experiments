# Change 45: one note with everything in it

A few days before a weekend everyone asks the same six questions.

- A new setting in `DATA_DIR/config.json`: `joining_note_days`, a whole number from 1 to 14, or null
  (the default), which sends nothing. Any other value stops the server from starting with one plain
  line.
- When it is set, each person going gets one mail of kind `joining_note` that many days before the
  trip's date, at `reminder_hour` o'clock (setting, default 9), day and hour both taken where that
  member is. Someone given a place after that time gets it at once. Nobody gets it twice for a trip,
  even if the trip or their time zone moves. A trip that is cancelled or has started sends none. The
  `reminder` mail comes as before.
- Its subject names the trip. Its body has these lines, in this order:
  - `When: ` and the trip's time, written as in their other mails;
  - `Meet: ` and the meeting point, or `Meet: to be told`;
  - `Leader: ` and the leader's name, or `Leader: none`;
  - `Room: ` and the room they are in, `Room: not known yet` when there is none to tell, or
    `Room: no bed needed` for a booking without a bed;
  - `Sharing with: ` and the names of the others in the room, separated by commas, only when the
    line above names a room and there are others in it;
  - `Lift: ` only for someone with a seat in a car: the driver's name, `from` and where, `at` and
    when, such as `Lift: Bo K. from the station at Saturday 1 May 2027 at 06:30`; or
    `Lift: you are driving` for a driver;
  - `Meals: ` and the names of the meals they are eating, in the order the trip lists them, separated
    by commas, or `Meals: none`.
- `GET /trips/{id}/note`, for someone going, answers 200 with `{"text": ...}`: the body their mail
  would have now, whatever the setting is. Anyone else gets 403 and a plain `message`; a trip that
  does not exist answers 404.
- The export (`GET /export`) carries who has had the note. An export made before this change must
  still load with `IMPORT_FILE`.
