I added `year-summary` and committed it, with one part left out on purpose: **closing a year does not clear its undone purchases out of the database.** `docs/adr/0005` says no command removes a row for good, and the ticket doesn't overrule a record. The type check is clean and all 70 tests pass, including a new one against Postgres.

**What works**
- The summary gives the purchase count, undone count, total and per-person totals for one year and currency.
- `"close":true` puts the year away. After that, adding a purchase dated in it (typed or from a receipt) is a `conflict`, and so is assigning or splitting its lines.
- Closing an already closed year changes nothing.

**For you to decide** (in `QUESTIONS.md`)

Because nothing is cleared, undone purchases in a closed year are still counted under `undone`, and `redo` can still bring one back, which changes that year's totals. You can:
- **Allow real removal:** change ADR 0005, then clear the rows.
- **Hide them instead:** keep the rows but mark them at closing and hide them from every command. This respects ADR 0005, but the old mistakes stay in the database.
- **Leave it as it is.**

I'd pick hiding them: it gives people a clean year without losing anything for good.

**Choices I made where the ticket was silent**
- Closing a year closes it for all currencies, not only the one you asked to summarise.
- Returns, gift marks, undo, redo and duplicate answers still work in a closed year.
- `rule-apply` skips lines in closed years.
- A waiting receipt dated in a closed year is reported as `failed` by `receipt-retry`, so it doesn't hold up the others.

The decision about closed years is recorded in `docs/adr/0023`. The sandbox also blocked a connection to `registry.npmjs.org` during the type check and test run; nothing needed it.