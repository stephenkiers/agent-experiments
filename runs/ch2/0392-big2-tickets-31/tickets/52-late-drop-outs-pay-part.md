# Change 52: late drop-outs pay a part

Someone who drops out at the last moment shares the trip's costs like those who went. For a sick
child that is harsh, and nothing at all is not fair on the others.

- Today, somebody who was going and leaves the trip within its last hours (`late_window_hours` in
  `DATA_DIR/config.json`, default 24) shares the costs as if they had come, guest included, unless
  `late_dropout_pays` is false.
- A new setting beside it: `late_dropout_percent`, a whole number from 0 to 100. The default is 100,
  which changes nothing. Any other value stops the server from starting with one plain line. When
  `late_dropout_pays` is false it makes no difference: they owe nothing.
- Each cost that is shared the usual way is then worked out by itself. First comes what the late
  drop-out would owe today, their own part and their guest's together. They owe that percent of it.
  What remains of the cost is shared equally, in the usual way, by the people who went, guests
  included, with the late drop-outs left out.
- If nobody at all is going, there is nobody to take over the rest, and the late drop-outs owe the
  whole cost as today.
- A cost with a `split` or a `shared_by` is not affected, whoever is named in it.
- In `GET /trips/{id}/settlement` each entry in `shares` has `late_dropout`, true for somebody who
  shares the costs as a late drop-out and false for everyone else. With 0 percent, they are in
  `shares` only if they owe or have paid something else.
- Somebody who dropped out late and then signed up again and is going is not a late drop-out.
- They may see the trip's costs and their own part of the settlement, whatever the percent.
- Accounts keep the figures they were settled with: changing the setting changes them only if the
  costs are reopened and settled again.

Example: Ann, Bo and Cy signed up, and Cy dropped out late. At 50 percent, a cost of 900 pence is 150
for Cy and 375 each for Ann and Bo.
