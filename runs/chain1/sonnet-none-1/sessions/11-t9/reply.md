Every amount now uses its currency's decimals: none for `JPY` and `KRW`, three for `KWD` and `BHD`, two for everything else. This covers what the engine reads, prints and rounds, and `currency-info` is added. It's committed as `4a9ce37`; the type check passes and all 35 tests pass.

A migration lets the database hold three decimals without rewriting any stored amount.

**One conflict to check.** Old data can hold amounts that yen can't express, such as a share of `33.34` from splitting 100 three ways. Keeping the value and printing no decimals can't both be done, so I kept the value and print it as `"33.34"`. It also means a line like `100.50` JPY can't be split by amount, and its last half yen can't be returned. If you'd rather round these once, that would be a follow-up change.

**Two smaller behaviour changes:**
- **Old returns:** each person's part of a return is now recalculated in yen or thousandths of a dinar, so their totals in those currencies can differ slightly from before.
- **Unknown line:** `return-add` or `line-split` by amount with something like `"12"` on a line that doesn't exist now gives `not_found`. It used to give `invalid_input`.

These are written up in `QUESTIONS.md`. That file is **not in the commit**, because this repository's `.git/info/exclude` lists it. I left that as it was; `git add -f QUESTIONS.md` will include it if you want it committed.