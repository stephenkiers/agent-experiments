The currency now decides the number of decimals everywhere the engine reads, prints or rounds money, and `currency-info` is in. All 87 tests and the type check pass, and the work is committed as `bc05371`.

I also built a database and a backup with the previous version of the engine. Migrating that database and restoring that backup into a new one gave identical totals.

**What changed underneath**
- Amounts are now counted exactly in thousandths, whatever the currency.
- **Duplicates:** they are now compared by value. Without that, an old `1200.00` yen purchase would not have matched a new `1200` one.
- **Run `migrate` once after updating:** there is one new migration, which marks receipts already waiting for their reader.
- **Older tests:** I changed the expected results in two of them, because the ticket reverses what they checked. These were zero yen printing as `"0.00"`, and `min_total: "1"` being refused.

**Decisions for you to check**
- **Old amounts the currency can't express:** examples are 12.50 yen, or 100 yen once split into 33.34, 33.33 and 33.33. The ticket says old amounts keep their value, but also that yen print without decimals, and here both can't hold. I kept the value, so these amounts, and totals that include them, still print with two decimals.
- **Receipts already waiting:** they may still use two decimals when retried. Otherwise a retry would fail and the receipt would be dropped.
- **Old returns in `KWD` or `BHD`:** they are now shared out to 0.001, so one person's total can move by a few thousandths. The overall total doesn't change.
- **Returns and splits by amount:** the currency is only known once the line is found. A missing line therefore gives `not_found`, unless the amount would be wrong in every currency.

These are written up in `QUESTIONS.md`. That file is on this repository's local git ignore list, so it is in the folder but not in the commit.