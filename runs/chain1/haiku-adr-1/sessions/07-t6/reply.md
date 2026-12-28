T6 is done and committed on branch `t6` as `20ceaac`. The four gift commands work, and the full test suite passes (83 of 83). The typecheck is clean, and I ran the commands end to end through `./bin/engine` against the Postgres database.

**What was built**
- **`gift-mark` / `gift-unmark`**: a gift is a mark on a line, kept apart from the line's owner. Marking again replaces the old mark, which is kept. Unmarking a line that isn't a gift is `conflict`.
- **`gift-year` / `gift-person`**: totals use each line's amount less its returns. Lines of purchases removed as duplicates are left out.
- **Every line now carries `gift`** (`null` when not a gift). This is an added field, so existing output keeps its shape. One existing test in `test/split.test.ts` compared a whole line object exactly, so I added `gift: null` to its expected value.
- **Migration `0005-gifts.sql`** adds a `line_gifts` table. **ADR 0019** records the decision.

**Decisions I made (also in QUESTIONS.md)**
- A gift on a fully returned line still counts, at `0.00`.
- A blank `occasion` is `invalid_input`.
- A gift on a purchase that is still an open duplicate case is counted until someone removes that purchase.
- Marking the same line twice at the same moment could fail with `internal_error` rather than replace cleanly. This is the same race already noted for returns. I left it alone.

**One thing to check:** `.git/info/exclude` in this repo lists `/QUESTIONS.md`, so the file is written to disk but not committed. I did not change that exclude. If you want the file in git, remove that line and commit it.

The sandbox also blocked one attempt by npm to reach the package registry. The tests ran without it.