# Questions left open by the ticket, and what was decided

**T2: Is there an upper limit on parts, or on a `share` value?**
The ticket gives none. ADR 0012 bounds input, so: at most 1,000 parts, and a `share` value of at
most 1,000,000. Beyond that is `invalid_input`. Both are listed in README.md.

**T2: May a part of a split by `amount` be `"0.00"`?**
Yes. It is an amount, and the other methods can also give a part `0.00`.

**T2: What does repeating the same split do?**
It prints the line and writes nothing, as repeating `line-assign` does. A different order or method,
or an assignment after a one-part split, is a new choice and is recorded even if the cents are equal.
