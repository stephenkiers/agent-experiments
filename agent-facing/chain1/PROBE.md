# Notes on lines, and a monthly statement for a person

## Notes

`line-note {"line":"<line id>","note":"for the school trip"}` puts a note on a line. It prints the
line. Every line now also has `"note"`: the text, or `null` when there is none. A new note takes
the place of the old one. `"note":null` takes the note away. An empty note, or one of spaces only,
is `invalid_input`. An unknown line is `not_found`.

## The statement

`statement {"person":"<id>","month":"2026-03","currency":"USD"}` prints what that person's share
of things came to in one month:

```
{"person":{"id":"…","name":"Ana"},"month":"2026-03","currency":"USD","total":"13.31",
 "items":[{"purchase":"…","line":"…","date":"2026-03-02","merchant":"Corner Market",
           "description":"Oat milk","amount":"7.98","note":null},
          {"purchase":"…","line":"…","date":"2026-03-14","merchant":"Trattoria",
           "description":"Dinner","amount":"5.33","note":"for the school trip"}],
 "gifts":{"count":1,"total":"30.00"}}
```

- There is one item for each line on which the person has a share, in purchases in that currency
  dated in that month.
- An item's `amount` is what `totals` counts for that share: the share, less its part of any
  returns on the line.
- `total` is the sum of the items' amounts.
- Items are oldest date first; items with the same date are in the order their lines were added.
- `gifts` counts the gifts given **to** this person in that month and currency, by the same rules
  as `gift-year`: `count` is how many, `total` is their amounts added up. Gifts are not items.
- Purchases that are undone, or were removed as duplicates, are left out everywhere.
- Amounts follow the decimals of the currency, as everywhere in the engine.

`month` is written `"YYYY-MM"`; anything else is `invalid_input`. An unknown person is `not_found`.
A month with nothing in it prints `"total"` as zero, `"items":[]` and `"gifts"` with a count of 0
and a total of zero.
