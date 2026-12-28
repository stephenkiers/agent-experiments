# 0002 Money is whole minor units of its currency

Every amount is stored and calculated as a whole number of the currency's smallest unit, with the
currency code beside it. No floating-point number ever holds money. The currency decides how many
decimals an amount has (ADR 0023):

| Currency | Decimals | Smallest unit | An amount looks like |
|---|---|---|---|
| `JPY`, `KRW` | 0 | 1 | `"1200"` |
| `KWD`, `BHD` | 3 | 0.001 | `"1.250"` |
| every other currency | 2 | 0.01 | `"12.50"` |

An amount is written with exactly the decimals of its currency, and printed the same way. When an
amount is divided, the parts add up to the whole exactly, and the rule for the leftover unit is
written in one place (`divideCents` in `src/core/money.ts`).

The code calls the number `Cents`. It is the number of the smallest unit, which is cents only for
the two-decimal currencies.
