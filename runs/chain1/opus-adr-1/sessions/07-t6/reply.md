The gifts ticket is finished and committed on branch `t6`. All 77 tests pass, including the ones that run against Postgres and the real `./bin/engine`.

- **Marking:** `gift-mark` and `gift-unmark` work as the ticket describes, and every printed line now has `"gift"`. Assigning, splitting or returning a line leaves its gift mark alone. A mark that is replaced or undone is kept in the database with when and why.
- **Reports:** `gift-year` and `gift-person` add up the gifts each time they are run, so later returns and removed duplicates are always reflected.
- **Database:** gifts are stored in a new table, so run `./bin/engine migrate` once on any existing database.
- **Decision record:** I added `docs/adr/0018-a-gift-is-a-mark-on-the-whole-line.md`.

The ticket left three things open. I wrote them in `QUESTIONS.md` with what I decided:

1. **A gift that was returned in full** still appears, with amount `0.00`, and is counted until it is unmarked.
2. **An `occasion` of `null` or blank text** is refused as `invalid_input`. Leave the field out when there is no occasion.
3. **A suspected duplicate that isn't settled yet** still counts, as it does in `totals`.

`QUESTIONS.md` is in the folder but not in the commit, because this repository's local git settings (`.git/info/exclude`) ignore it. I left that setting as it was.