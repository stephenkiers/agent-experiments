# 0017 A possible copy is flagged and kept open until a person decides

A purchase that has the same merchant (ignoring capitals and spaces at either end), date,
currency and total as an earlier purchase is still added. The engine records the earliest such
purchase, in the order added, as `duplicate_of`, with the reason (ADR 0006). The case stays open
until a person resolves it:

- keep=true: the purchase is real. `duplicate_of` is cleared and the case closes.
- keep=false: the purchase was a mistake. It is marked removed, with when and why (ADR 0005),
  and leaves every list and total. Removed purchases never count as an earlier copy.

Each decision is kept in `duplicate_resolutions`. Nothing is blocked on the copy check.
