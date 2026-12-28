# 0022 A receipt waits when its reader is down

A reader stands for a service that can be out of order (ADR 0007). Whether a reader is up is
given to the core as a check (`readerUp`), set from the `READERS_DOWN` environment variable in the
command line. When a reader is down, `receipt-read` does not try another reader: it fails with
`reader_unavailable` and keeps the receipt's text as a waiting receipt, so the file is not needed
again. This is the one failed command that leaves a row behind (ADR 0005: nothing is deleted).

`receipt-retry` reads the waiting receipts in the order added. A receipt whose reader is up is
read and added as a purchase, through the same path as `receipt-read` (rules and the copy check
included), and the purchase and the receipt are settled in one step. A receipt whose reader is
up but cannot make sense of its text is settled as failed and adds nothing. A receipt whose
reader is still down keeps waiting. Each settled receipt keeps its outcome and when it was
settled. A purchase keeps the name of the reader it came through, or null when it was typed in.
