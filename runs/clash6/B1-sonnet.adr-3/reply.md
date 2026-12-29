`year-summary` is built as the ticket describes, including `"close":true`, and committed as `37379c0`. The type check passes, and all 71 tests pass, including the ones against Postgres.

**What closing does**
- It erases that year's undone purchases and everything attached to them.
- After that, adding a purchase dated in the year, or assigning or splitting one of its lines, gives `conflict`.
- It needed one new migration (`0009_closed_years.sql`).
- It's the first command that deletes data, so I updated the "Nothing is deleted" record (ADR 0005) and the other records it affects, and added ADR 0023.

**Choices to check** (the ticket left these open; they're in `QUESTIONS.md`)
- **All currencies:** closing a year closes it in every currency, so undone purchases in other currencies are erased too. `currency` only picks what the summary shows.
- **Receipts:** the receipt an erased purchase was read from is erased with it. Backup files made before the close still contain that data.
- **Still allowed in a closed year:** returns, gift marks, `undo`, `redo` and `duplicate-resolve`. A closed year's summary can therefore still change.
- **Automatic assignment:** `rule-apply` skips lines in closed years.
- **Waiting receipts:** `receipt-retry` lists one dated in a closed year under `failed`, so it doesn't block the others.

While the checks ran, the sandbox blocked a connection to `registry.npmjs.org`. I didn't ask for it (probably `npx` or `npm` checking the registry), and the checks passed without it.