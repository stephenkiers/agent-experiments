# Change 16: sign-ups close the day before

"Book by the day before" is easier to tell people than a number of hours.

- A new setting in `DATA_DIR/config.json`: `signup_closes_day_before`, true or false, default
  false, which changes nothing. Any other value stops the server from starting with one plain line.
- When it is true, a sign-up made after the end of the day before the trip's date is refused with
  409 and a plain `message`. Dropping out still works, and so does accepting an offered place.
  When `signup_closes_hours` is also set, whichever closes sign-ups first applies.
- Every trip returned by `GET /trips` and `GET /trips/{id}` has `signup_closes_at`: the time (UTC,
  written like other times) from which the caller's sign-up is refused for this reason or for
  `signup_closes_hours`, or null when neither setting is on.
- What `signup_closes_hours` promised on its own still holds.
