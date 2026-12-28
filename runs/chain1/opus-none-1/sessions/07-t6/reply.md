The gifts ticket (T6) is finished and committed on `t6`. All 55 tests and the type check pass. I also migrated a database made by the previous version, and its stored data came through unchanged.

- **Marking:** `gift-mark` and `gift-unmark` work as the ticket describes. Every line now has a `gift` field, separate from who the line is for, so reassigning or splitting a line keeps its gift mark.
- **Reports:** `gift-year` and `gift-person` give amounts less returns, in the order the ticket sets.
- **Code:** the logic is in `src/gifts.ts`, the schema change is a new migration step, and the tests are in `test/gifts.test.ts`. I also updated the README and added the new `gift` field to what `test/engine.test.ts` expects.

The ticket left four points open. I decided them as follows and wrote them in `QUESTIONS.md`:

- **Fully returned gifts:** they stay in the lists at `"0.00"` and still count.
- **Suspected duplicates:** gifts in a purchase that only looks like a duplicate count until it is removed, as in `totals`.
- **Blank or `null` occasion:** this is `invalid_input`; leave the field out to give no occasion.
- **Unknown person in `gift-person`:** this is `not_found`. A person with no gifts in that currency gets `[]`.

`QUESTIONS.md` is in the folder but not in the commit, because this repository's local git exclude list ignores it.