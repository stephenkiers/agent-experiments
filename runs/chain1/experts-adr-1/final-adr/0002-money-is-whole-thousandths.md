# 0002 Money is whole thousandths, and the currency decides the decimals

Every amount is stored and calculated as a whole number of thousandths, for every currency, with the
currency code beside it. No floating-point number ever holds money. One table in the core says how
many decimals a currency has (JPY and KRW 0, KWD and BHD 3, every other 2); reading, writing, the
input limits and the smallest unit all come from it. An amount is read and written with exactly
those decimals. The search bounds `min_total` and `max_total` belong to no currency and take 0, 2 or 3.

When an amount is divided, each part is rounded down to the currency's smallest unit, what is left
goes a unit at a time in order, and the parts add up to the whole exactly. The rule is written in one
place.

Amounts stored when every currency had two decimals keep their value, so a yen or won amount may hold
a fraction. It is never rounded. An amount, or a sum, that has such a fraction is written with two
decimals. It cannot be typed in: a return of such a line takes whole yen only, and when the line is
divided again the fraction goes to the parts in order, after the whole units.
