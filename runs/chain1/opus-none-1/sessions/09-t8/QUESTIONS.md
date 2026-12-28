# Questions

**What is `reader` for purchases that were read from a receipt before this was recorded?**
The database never stored which purchases came from `receipt-read`, so they cannot be told from
typed-in ones. Decided: `null` for every purchase from before the change.

**What if the reader is down and the file is not text at all, or plainly in the wrong layout?**
Decided: it waits like any other receipt (`reader_unavailable`), because only the reader judges the
content. `receipt-retry` then reports it under `failed`. A path that is not a readable file, such as
a folder, is `invalid_input` at once and nothing is kept.

**What if the same file is read twice while the reader is down?**
Decided: it waits twice. On retry both are added, and the second is an open duplicate, just as when
the reader is up.

**May a merchant or description in the `columns` layout hold a `|`?**
The layout has no way to write one. Decided: a line with too many values is `invalid_input`.
