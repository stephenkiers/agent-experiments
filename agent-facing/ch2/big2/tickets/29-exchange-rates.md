# Change 29: the club's own exchange rates

People typing in rates get them wrong. The treasurer would rather set them once.

- A new setting in `DATA_DIR/config.json`: `exchange_rates`, an object from currency (three capital
  letters) to a number above 0, what one unit is worth in the club's money, such as
  `{"KGS": 0.0091, "HNL": 0.0302}`. The default is `{}`. Any other value stops the server from
  starting with one plain line.
- A cost sent with `foreign_amount` and `currency` but no `rate` now takes the club's rate for that
  currency, where it was refused before; its `rate` then shows that rate as text, such as
  "0.0091". With no club rate for that currency it is still refused with 400 and a plain
  `message`. A rate given with the cost is used as before.
- A cost keeps the rate it was recorded with: changing the setting later changes no cost already
  recorded.
- `GET /rates`, anyone logged in, answers 200 with `{"rates": {"KGS": "0.0091", ...}}`, rates as
  text.
