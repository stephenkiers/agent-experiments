# Change 6: who is cooking

Members ask the organisers who is cooking on which night, and offer to help by email.

- Each meal in `GET /trips/{id}/meals` has `cook_name` and `shopper_name` beside `cook` and
  `shopper` (member numbers); each is null when nobody has that job.
- A member going on the trip may take a job: `POST /trips/{id}/meals/{meal_id}/volunteer` with
  `{"role": "cook"}` or `{"role": "shopper"}` answers 200. With `"volunteer": false` added, they
  give the job up if they hold it. Taking a job you already hold changes nothing.
- A role that is neither word is refused with 400; a job someone else holds, a caller who is not
  going, or a trip that is cancelled or has started, with 409; each with a plain `message`. A
  trip or meal that does not exist answers 404. Organisers still name or clear a cook or shopper
  with `PATCH /trips/{id}/meals/{meal_id}` (`cook`, `shopper`).
- From now on, everywhere: a member who is not an organiser never sees another member's email
  address or phone number, and sees another member's name only in short form: the first word and
  the first letter of the last word with a dot ("Mary O." for "Mary O'Brien"; a one-word name in
  full). Organisers see full names. The one exception: a mail asking someone to pay still names
  the person to be paid in full, as today.
