# 0012 A reader turns receipt text into the purchase input

A reader is a plug-in (ADR 0001). It takes the text of a receipt and returns the same fields that
`purchase-add` takes, with amounts still as text, so `receipt-read` hands them to the same
checks as `purchase-add`. A reader never reads files itself, never reads photos and never uses
the network: the command reads the file and passes the text in. The readers are `plain` and
`columns`, registered by name in `src/readers/index.ts`; `receipt-read` picks one by its name,
`plain` when none is given. A reader that checks its own layout (such as `columns` checking that
TOTAL is the sum of the items) refuses with `invalid_input`; values are checked by `purchase-add`.
