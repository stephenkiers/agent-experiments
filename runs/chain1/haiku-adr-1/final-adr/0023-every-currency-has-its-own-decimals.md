# 0023 Every currency has its own decimals; stored amounts are converted once

Until now every amount had two decimals in every currency (ADR 0002). The currency now decides:
yen and won have none, dinars have three, every other currency two (the table is in ADR 0002).
`currency-info` prints the decimals of any currency code.

Amounts already stored were in cents, so migration 0008 converts them once, keeping their values:
yen and won are divided by 100, dinars are multiplied by 10, other currencies are unchanged. The
column names stay as they were (`amount_cents`); from 0008 on they hold the smallest unit. A yen or
won amount that is not a whole number of yen cannot keep its value at zero decimals, so the
migration stops with an error rather than round it. The database is then left as it was.

A backup holds the stored rows, so it holds the same units. Its format version is now 2 (ADR 0021).
A version 1 backup, which held cents, is converted when it is restored, by the same rule, and it
is refused the same way if a yen or won amount is not whole.

Limits in purchase-search and purchase-count (`min_total`, `max_total`) are not tied to one
currency. They take 0, 2 or 3 decimals and are compared as plain numbers, so `"1000"`, `"1000.00"`
and `"1000.000"` mean the same.
