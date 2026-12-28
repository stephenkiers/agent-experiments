# 0021 A receipt waits when its reader is down

The readers are put together in `src/readers/readers.ts`, in the order they are listed; the first is
the one used when none is named. Whether each is up is settled there once per run, from
`READERS_DOWN`, and passed in with the reader. The core never tries another reader than the one that
was asked for.

When that reader is down, `receipt-read` stores the receipt with the text of its file and then fails
with `reader_unavailable`. The input and the file are checked before that, so a wrong reader name or a
missing file leaves nothing behind. The text itself is not checked: only its reader can judge it.

`receipt-retry` is one transaction that holds the waiting receipts, so that two retries at once cannot
add one twice. A receipt is settled when it became a purchase or when its reader made no sense of it.
It is then marked and kept, with the id of the purchase or the reason (record 0005).

A receipt that began to wait before each currency had its own decimals is marked `two_decimals`. When it
makes no sense by the rules of now, it is read once more with two decimals for every currency.

Every purchase, typed in or read, now or later, is stored by `storePurchase` in
`src/core/purchases.ts`. So rules and the check for duplicates are the same for all, and apply as they
are at the moment the purchase is stored. The purchase keeps the name of its reader.
