# Change 78: what we still need from you

Before every weekend one of us goes through four lists to see who has not done what.

- `GET /trips/{id}/missing` answers 200. An organiser gets
  `{"people": [{"member_id", "name", "missing": [...]}]}`: everyone going from whom something is
  missing, in sign-up order. Any other member who is going, the leader included, gets
  `{"missing": [...]}`, their own. Anyone else gets 403. A trip that does not exist answers 404.
- `missing` holds these words, in this order, each when it applies:
  - `phone`: the club has no phone number for them;
  - `emergency`: they have no emergency contact;
  - `answers`: they have not answered every required question of the trip, and can still answer;
  - `deposit`: the deposit recorded for them is less than what is due;
  - `diet`: the trip has a meal, and they have never told the club what they eat (`PUT /diet`).
- `POST /trips/{id}/missing/ask`, for organisers and the trip's leader (other members get 403), sends
  each person going from whom something is missing a mail of kind `missing`, and answers 200 with
  `{"asked": N}`, how many members it was sent to. Somebody who has had such a mail about this trip in
  the last 24 hours is left out.
- The subject of the mail names the trip. The body has one line for each thing, in the same order:
  `Your phone number`; `Somebody to ring in an emergency`; `Your answer to: ` and the question, one
  line for each question; `Your deposit: ` and the amount still missing, such as
  `Your deposit: £20.00`; and `What you eat`.
- A new setting in `DATA_DIR/config.json`: `missing_days`, a whole number from 1 to 30, or null (the
  default), which sends nothing. Any other value stops the server from starting with one plain line.
  When it is set, each person going from whom something is missing gets that mail that many days
  before the trip's date, at `reminder_hour` o'clock (setting, default 9), day and hour both taken
  where that member is. It is sent once for a trip, also when they have been asked by hand before.
- Somebody who gets a place after that time gets it at once, if something is missing. Somebody from
  whom nothing was missing at that time gets nothing later.
- A trip that is cancelled or has started sends no such mail, and `ask` is then refused with 409 and a
  plain `message`. `GET` still answers.
- The export (`GET /export`) carries who has been asked and when, so that nobody is asked twice by a
  club started again from it. An export made before this change must still load with `IMPORT_FILE`.
