# Change 7: put a cancelled trip back on

A trip cancelled for weather is sometimes back on the next day.

- `POST /trips/{id}/reopen`, organisers only. Answers 200.
- A cancelled trip that has not started is open again: `cancelled` is false, and everyone who
  was booked when it was cancelled is booked as before, going or waiting, in the same order.
- Each of those members is sent one email of kind `reopened` saying the trip is back on. Its
  wording lives with the other emails.
- Reopening a trip that is not cancelled changes nothing, sends nothing and answers 200.
- A cancelled trip whose start time has passed cannot be reopened: 409 and a plain `message`.
