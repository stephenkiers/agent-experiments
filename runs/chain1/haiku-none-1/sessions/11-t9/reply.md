T9 is done and committed on a new branch `t9` (commit `2ea8d41`), not merged into `main`. The full suite passes (90 of 90) and `tsc --noEmit` is clean.

**What changed**
- **Decimals by currency:** JPY/KRW take 0 decimals, KWD/BHD take 3, and everything else takes 2. Line amounts, totals, shares, splits, returns, gifts, search, counts, and both receipt layouts all follow this.
- **Rounding:** splits round down in the currency's smallest unit and hand out the leftover units from the first part. The ticket's examples (`34/33/33` for JPY, `0.334/0.333/0.333` for KWD) are covered by tests.
- **`min_total` / `max_total`:** accept 0, 2 or 3 decimals and compare as plain numbers.
- **`currency-info`:** new command, answers for any three-capital-letter code.

**Decisions I made (the ticket left these open)**
- **Storage:** every amount is stored as thousandths for every currency. Storing in each currency's own unit would have forced rounding of old yen values with cents, so this keeps every old value exact.
- **Existing databases:** `migrate` multiplies old stored amounts by 10 once, then records a marker in a new `engine_meta` table, so running it again changes nothing. Commands refuse a database without that marker.
- **Backups:** the format is now version 2. Version 1 files are still restored, with their amounts converted.
- **Two existing tests:** they wrote yen amounts with two decimals, which the ticket now rejects, so I switched them to USD. Their purpose is unchanged.
- **New tests:** `test/currency.test.ts` covers the ticket's examples, the migration of an old database, and restoring a version 1 backup.

**Not done as you asked**
- **`QUESTIONS.md`:** written, with all the decisions above, but **not committed**. `.git/info/exclude` lists `/QUESTIONS.md`, so git ignores it. I didn't change that local setting. To commit it, remove that line from `.git/info/exclude` and add the file.

**Noticed, not changed:** `gift-year` and `gift-person` still count gifts on undone purchases and still subtract undone returns. This predates T9 and belongs in its own ticket; it's also in QUESTIONS.md.