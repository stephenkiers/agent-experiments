# 0002 Each currency has its own decimals

Each currency has its own decimals: none for `JPY` and `KRW`, three for `KWD` and `BHD`, two for
every other. `decimalsOf` in `src/core/money.ts` is the one list. An amount is read and printed
with exactly those decimals. A bound that applies to all currencies (`min_total`, `max_total`)
takes any of them and is compared as a plain number.

In the core every amount is a whole number of thousandths, whatever its currency, with the currency
code beside it. No floating-point number ever holds money. When an amount is divided, the parts add
up to the whole exactly, and the rule for what is left over is written in one place: `divide` in
`src/core/money.ts`. Each part is rounded down to the currency's smallest unit (1 yen, 0.01 dollar,
0.001 dinar), and the units left over go one each to the parts in the order they were given. Where
a part has a limit, what it cannot take passes to the next one.

Stored amounts are in the `*_cents` columns, in hundredths, with one decimal for a dinar's third
place. The storage converts.

Amounts stored when every currency had two decimals are never rewritten or rounded. One that is
finer than its currency now allows, such as 33.34 yen, is printed with the decimals it needs, and
what `divide` cannot place in whole units goes with them as a smaller last piece.
