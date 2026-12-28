# Questions for T9, and what was decided

## Old yen and won amounts with a fraction

Before T9, `"12.50"` could be stored in `JPY` or `KRW`. The ticket says stored amounts keep their
value, and also that `JPY` is printed with no decimals. Such an amount cannot do both.

**Decided:** it keeps its value. It, and any sum or share that comes to a fraction, prints with
exactly two decimals. Whole values print with none. `migrate` does not fail on them.

What follows from this: a line of `12.50 JPY` cannot be returned in full (`0.50` is left) and cannot
be split by amount, because no fraction can be typed in. The other ways of splitting work.

## Waiting receipts written the old way

A receipt that waited for its reader before T9, with `"1200.00"` in `JPY` or `"1.25"` in `KWD`, is
read by the new rules on `receipt-retry`.

**Decided:** it is reported in `failed` and deleted, like any other receipt that cannot be read.
There is no second reader for the old form. To keep such receipts, retry them (with the reader up)
before upgrading.

## Returns made before T9 in yen or won

Stored amounts do not change, but how a return is divided among the people of a line is worked out
each time. **Decided:** old returns are divided in whole yen or won too, so `totals` can differ by
under one unit per share from what it printed before.
