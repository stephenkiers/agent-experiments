The whole ticket is built and committed (`d86d23a`). The typecheck passes and all 24 tests pass, including a new end-to-end test for gifts.

- **Commands:** `gift-mark`, `gift-unmark`, `gift-year` and `gift-person` work as the ticket describes.
- **Lines:** every printed line now has a `gift` field, which is `null` when it isn't a gift.
- **Database:** a new migration step adds a `gifts` table, so run `./bin/engine migrate` once on an existing database.
- **Duplicates:** removing a purchase as a duplicate now removes its gift marks too.
- **Existing tests:** I added `gift: null` to the line objects they expect.

I wrote these decisions in `QUESTIONS.md`; change any you'd want otherwise:

- A blank or `null` `occasion` is `invalid_input`. Leave the field out when there's no occasion.
- A fully returned gift is still listed, at `"0.00"`, and still counts.
- Possible duplicates that haven't been resolved are counted, as `totals` already does.
- A return comes off the gift in the year of the purchase, whenever the return happened.

`QUESTIONS.md` is in the folder but not in the commit, because this repository's `.git/info/exclude` lists it and I didn't override that.