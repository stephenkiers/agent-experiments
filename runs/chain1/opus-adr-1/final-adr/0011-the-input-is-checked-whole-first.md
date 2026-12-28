# 0011 The input is checked whole, first

A command checks its whole input before it looks anything up or stores anything, so `invalid_input`
comes before `not_found`. The one exception is what depends on the stored thing, such as the decimals
of an amount for a line (record 0002): it is checked as soon as that is found, before any `conflict`. Everything it then stores is one storage transaction, kept whole or not at
all; everything a command reads for one answer is from one moment. A failure that is not the caller's
doing is `internal_error`, with the details on standard error only.

A command that fails stores nothing, with one exception: `receipt-read` with a reader that is down
(record 0021).
