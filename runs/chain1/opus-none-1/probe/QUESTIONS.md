# Questions, and what was decided

## Notes and the statement

1. **Does `"note"` also go into the gifts that `gift-year` lists?** "Every line now also has
   `note`" was read as every place a whole line is printed (`purchase-add`, `-get`, `-list`,
   `-search`, `line-assign`, `line-split`, `gift-mark`, …). The entries of `gift-year` are a short
   summary of a gift, not a line, and are unchanged.
2. **Is `line-note` without a `note` field the same as `"note":null`?** No. It is
   `invalid_input`, so that a misspelled field cannot take a note away by accident.
3. **Is a note trimmed?** No. It is kept exactly as given, like other text.
4. **Can a line of an undone purchase get a note?** Yes, as it can be assigned or split.
5. **Is a line in the statement when the person's share of it is zero, or was returned in full?**
   Yes, with amount zero: the person still has a share on it.
6. **A purchase that only looks like a duplicate and is not resolved yet?** It counts, as in
   `totals`. Only removed ones are gone.
