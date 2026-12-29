# 0022 A receipt waits while its reader is down

When a reader is down, `receipt-read` fails with `reader_unavailable` and keeps the file's text,
the path and the reader's name. It never tries another reader (ADR 0007). This is the one failed
command that stores something, in a write of its own before the failure is reported.
`receipt-retry` handles all waiting receipts in one write, so two runs at once cannot add one
twice. A receipt that stops waiting is kept with the purchase it became, or why it could not be
read (ADR 0005, ADR 0006).

A layout (`src/readers`) only turns text into fields. Whether its service is up is wrapped around
it, today from `READERS_DOWN`. Readers run inside the process, so retry calls them while it holds
the write lock; a reader that goes over the network would have to be called outside it.
