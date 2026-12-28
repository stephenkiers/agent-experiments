# 0002 Money is whole smallest units

Every amount is stored and calculated as a whole number of the smallest unit of its currency, with
the currency code beside it: 1 yen, 0.001 dinar, 1 cent. How many decimals a currency has is written
in one place, `src/core/money.ts`, and an amount becomes text or is read from text only there, always
together with its currency. No floating-point number ever holds money.

When an amount is divided, the parts add up to the whole exactly, and the rule for the leftover units
is written in one place. That place is `src/core/divide.ts`, used by splits and by returns: every part
is rounded down to a whole unit, and the units left over go one each to the parts in the order given.

An amount for a line is read in the currency of that line, so its decimals can only be checked once the
line is known. What is an amount in no currency is refused before that. Decimals that are wrong for the
currency are `invalid_input`, and are reported before any `conflict`.

Before migration 0008 every amount was in cents. That migration kept the value of each. Where a yen or
won amount was not whole, it is rounded by the rule above within what belongs together: the lines of a
purchase, the shares of a line, the returns on a line. Only amounts that were not whole get a leftover
unit. What was stored is kept beside the new amount, in `cents_before`. The rules for this are in the
database function `amounts_from_cents`, which restoring an old backup uses too (record 0020).
