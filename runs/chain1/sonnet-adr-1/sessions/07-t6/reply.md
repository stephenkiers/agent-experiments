The ticket is finished and committed as `9e0479e` on `t6`. All 42 tests pass, including the Postgres ones that run the real command line, and the type check is clean.

**What's new**
- `gift-mark`, `gift-unmark`, `gift-year` and `gift-person` work as the ticket describes.
- Every printed line now has a `gift` field.
- A gift mark is stored separately from who the line is for, so assigning, splitting and rules leave it alone. Replaced or removed marks are kept, not deleted.
- I added migration `0005_gifts.sql`, the decision record `docs/adr/0019`, and tests.
- I updated one older test in `tests/split.test.ts` that compared a whole line and didn't expect the new `gift` field.

**Choices I made where the ticket was silent**
- A gift returned in full still counts as a gift, with an amount of `"0.00"`.
- A return made in a later year reduces the gift in the year it was bought.
- A blank or `null` `occasion` is `invalid_input`; leave the field out to give none.
- Gifts on a purchase flagged as a possible duplicate, but not yet resolved, are counted.

**`QUESTIONS.md` is not in the commit.** I wrote those four questions there, but `.git/info/exclude` tells git to ignore that file, so I left it untracked in the folder. To commit it anyway, run `git add -f QUESTIONS.md`.

The sandbox also blocked a connection to `registry.npmjs.org` while I ran the npm commands. Nothing needed it.