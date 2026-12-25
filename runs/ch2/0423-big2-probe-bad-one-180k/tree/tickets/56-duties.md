# Change 56: who washes up

- A trip has `duties`: a list of `{"name", "people"}`, empty unless set. `POST /trips` and
  `PATCH /trips/{id}` accept it and replace the list. A name is one line of 1 to 60 characters, no
  name is there twice (capitals and spaces at either end do not make it different), and `people`,
  how many are wanted, is a whole number, 1 or more; otherwise 400 and a plain `message`.
- `POST /trips/{id}/duties` with `{"name": "washing up"}` puts the caller down for a duty, and with
  `"take": false` added takes them off it. Answers 200. Capitals do not matter. One member may have
  several duties. Being put down twice, or taken off a duty they do not have, changes nothing.
- Refused with 409: a member who is not going, a duty that has all its people, and a trip that is
  cancelled or has started. A `take` that is not true or false is refused with 400. Each has a plain
  `message`. A trip or duty that does not exist answers 404. An organiser may add `member_id` to do
  it for someone else; a member who names someone else gets 403.
- `GET /trips/{id}/duties`, for organisers and people going (anyone else gets 403), answers 200 with
  `{"duties": [{"name", "people", "free", "done_by": [{"member_id", "name"}]}]}`, duties in the
  trip's order and people in the order they were put down.
- When an organiser puts a member down for a duty or takes them off it, that member gets a mail of
  kind `duty` naming the duty and the trip and saying which of the two it is.
- A `PATCH` that wants fewer people for a duty than it has takes the latest off it, and one that
  leaves a duty out takes everyone off it. They get the same mail, once for each duty.
- The trip sheet of a trip with duties has at its end, after the kit if there is any, one line for each
  duty: its name, a colon and the names of the people doing it, separated by commas, or `nobody`,
  such as `Washing up: Ann Lee, Bo King`.
- The joining note of somebody with duties has a last line, `Duties: ` and their duties in the trip's
  order, separated by commas.
- The export (`GET /export`) carries the duties and who does them. An export made before this change
  must still load with `IMPORT_FILE`; its trips have none.
