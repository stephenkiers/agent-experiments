# Change 41: questions we ask when people book

Do you need crampons? Which train? We ask, and the replies end up in five inboxes.

- A trip has `questions`, up to 10, none unless set, each `{"text", "choices", "required"}`: the text
  is 1 to 200 characters; `choices` is a list of 2 to 10 different texts of 1 to 50 characters, or
  null (the default) for a free answer; `required` is true or false (the default).
- `POST /trips` and `PATCH /trips/{id}` accept `questions` and replace the list. Every trip returned
  by `GET /trips` and `GET /trips/{id}` shows them with an `id` each. A trip's questions are
  numbered from 1 in the order they come, and a number is never used again on that trip. On `PATCH`,
  an entry sent with its `id` stays the same question and keeps its answers, less any that are no
  longer among its choices; an entry with no `id` is new; one left out is gone with its answers. An
  `id` the trip does not have, or any other bad value, is refused with 400.
- A trip also has `answers_by`, a date `YYYY-MM-DD` or null (the default), set in the same two calls:
  the last day on which members can answer.
- `PUT /trips/{id}/answers` with `{"answers": {"1": "Yes", "2": null}}` answers 200. It is for anyone
  booked, going or waiting. Questions not mentioned keep their answer and null clears one. A free
  answer has 1 to 500 characters; an answer to a question with choices is one of them. An unknown
  question or a bad answer is refused with 400 and nothing is kept. Refused with 409: somebody with
  no booking, a cancelled trip, and an answer given after the last day. An organiser may add
  `member_id` to answer for someone booked, also after the last day; a member who names someone
  else gets 403.
- `GET /trips/{id}/answers`: a member who is booked gets `{"answers": {...}}`, their own and nobody
  else's; one who is not gets 403. An organiser gets `{"people": [{"member_id", "name", "status",
  "answers", "missing"}], "counts": {...}}`: people going first, then waiting, `status` being
  `going` or `waiting`, `missing` the ids of required questions they have not answered. `counts` has,
  for each question with choices, how many people going gave each one, such as
  `{"1": {"Yes": 3, "No": 0}}`; a guest is not counted.
- Answers stay when someone waiting gets a place, and are gone when a booking ends.
- The export (`GET /export`) carries it all. An export made before this change must still load with
  `IMPORT_FILE`; its trips have no questions.
