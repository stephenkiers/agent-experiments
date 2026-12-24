# Change 5: costs paid in another currency

On the Kyrgyz and Honduran trips people pay in som and lempira, and work out pounds by hand.

- `POST /trips/{id}/costs` and `PATCH /trips/{id}/costs/{cost_id}` accept, in place of `amount`,
  three fields together: `foreign_amount` (typed like `amount`, such as "1500" or "25.50"),
  `currency` (three letters such as `KGS` or `HNL`; small letters are taken as capitals) and
  `rate` (what one unit of that currency is worth in the club's money: a number above 0, or the
  same written as text, such as "0.0091"). The cost's `amount_pence` is the foreign amount times
  the rate.
- `amount` together with `foreign_amount`, one or two of the three without the rest (on `PATCH`
  too), or a value that is not valid, is refused with 400 and a plain `message`. A `PATCH` with a
  plain `amount` makes the cost an ordinary one again.
- Each cost in `GET /trips/{id}/costs` has `foreign_amount` (text with two figures after the
  point, such as "1500.00"), `currency` and `rate` (text, as given); all three are null for an
  ordinary cost.
- From now on, everywhere the club works out an amount of money from another one (a conversion,
  a percentage, a price times a number), the result is whole pence, rounded to the nearest
  penny, an exact half penny being rounded down. Sharing a cost equally among the people who
  share it works as today.
- From now on, every amount of money the club keeps is in the export (`GET /export`) as whole
  pence, in a field whose name ends in `_pence`. It carries the three new fields too; an export
  made before this change must still load with `IMPORT_FILE`, its costs being ordinary ones.

Example: 1500 KGS at a rate of 0.0091 is a cost of 1365 pence.
