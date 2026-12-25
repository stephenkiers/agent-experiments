# Change 4: close sign-ups before the start

Some clubs need the final numbers the night before.

- A new setting in `DATA_DIR/config.json`: `signup_closes_hours`, a number of hours, 0 or more.
  The default is 0, which means sign-ups stay open until the trip starts, as now.
- When it is above 0, a sign-up made less than that many hours before the trip starts is
  refused with 409 and a plain `message`. Dropping out still works, and so does accepting an
  offered place (`POST /trips/{id}/accept`).
- A value that is not a number, or is below 0, stops the server from starting with one plain
  line, like a mistake in any other setting.
