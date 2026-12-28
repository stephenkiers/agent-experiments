# Questions

**What should `reader` be for purchases stored before this change?** Until now the engine did not
record whether a purchase was typed in or read from a receipt, so it cannot be told apart afterwards.
Decided: `null` for all of them, also those that came through `receipt-read`. If you know which ones
were read, they can be set to `plain` by a later migration.

**Is a waiting receipt with a readable layout but a wrong value (such as 30 February) "failed" too?**
`receipt-read` refuses such a receipt with `invalid_input`, the same as one with a wrong layout.
Decided: yes. It stops waiting, adds nothing, and is listed in `failed`.

**What if the same file is given again while its reader is still down?** Decided: it waits twice, and
after the retry the second purchase is marked as a possible duplicate, as when a receipt is read twice.
