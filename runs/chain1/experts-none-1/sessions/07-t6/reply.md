T6 is done and committed as `63f195a`. The type check is clean and all 39 tests pass, including the new ones in `test/gifts.test.ts`.

- **Commands:** `gift-mark`, `gift-unmark`, `gift-year` and `gift-person` work as the ticket describes.
- **Lines:** every printed line now has a `gift` field, either `{to, occasion}` or `null`.
- **Database:** a new migration (number 4) adds the two gift columns. I tested upgrading an older database that already had data, and its lines come out as not gifts.

I wrote three open questions and my decisions to `QUESTIONS.md`:
- **Blank occasion:** `null` or blank text for `occasion` is rejected. To give none, leave the field out.
- **Removed duplicates:** a gift mark on a removed duplicate does not move to the original purchase.
- **Full returns:** a gift returned in full still counts, at `"0.00"`.

`QUESTIONS.md` is not in the commit, because `.git/info/exclude` keeps it out of git, as it does `TICKET.md` and `PLAN.md`. It is in the project folder.

During the test run the sandbox also blocked a connection to `registry.npmjs.org`, probably npm checking for updates. The tests did not depend on it.