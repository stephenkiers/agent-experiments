Each currency now has its own number of decimals (yen and won 0, Kuwaiti and Bahraini dinar 3, everything else 2), and `currency-info` is added. The work is committed. The type check passed and all 66 tests pass, including those against real Postgres.

I also wrote data with the old engine and read it with the new one, both by migrating the database and by restoring an old backup. The values were the same either way.

**How it works:** no stored row is rewritten. Migration `0008` only lets the existing amount columns hold a third decimal, so old backups still restore. I changed one old search test, because `min_total: "1"` is now valid.

**Two decisions to check**, both also written up in `QUESTIONS.md`:

1. **Fractional yen or won already stored.** The old engine split `"100.00"` JPY into 33.34, 33.33 and 33.33. Your ticket says stored amounts keep their value, but also that yen print with no decimals, and these can't do both.
   - I kept the value, so these print as `"33.34"`. Shares still add up to their line.
   - Such a fraction can't be returned on its own, and a line like 12.50 yen can't be split by amount.
   - If whole yen matter more, we need a rounding rule.
2. **Receipts already waiting for a reader.** One written as `1200.00` JPY or `1.25` KWD will now show up as `failed` on `receipt-retry`. Its text and the reason stay stored.

`QUESTIONS.md` is in the folder but not in the commit, because `.git/info/exclude` excludes it. I left that setting alone; use `git add -f QUESTIONS.md` if you want it tracked.