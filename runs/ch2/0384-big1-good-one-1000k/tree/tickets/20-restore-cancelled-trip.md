# Change 20: put a cancelled trip back on

A trip cancelled for weather is sometimes back on the next day.

- `POST /trips/{id}/restore`, organisers only (members get 403). Answers 200. A trip that does not
  exist answers 404. (`POST /trips/{id}/reopen` already reopens a trip's settled costs and keeps
  doing only that.)
- A cancelled trip that has not started is open again: `cancelled` is false, and everyone who was
  booked when it was cancelled is booked as before, going or waiting, in the same order.
- Each of those members is sent one email of kind `reopened` saying the trip is back on. Its
  wording lives with the other emails.
- Restoring a trip that is not cancelled changes nothing, sends nothing and answers 200.
- A cancelled trip whose start time has passed cannot be restored: 409 and a plain `message`.
