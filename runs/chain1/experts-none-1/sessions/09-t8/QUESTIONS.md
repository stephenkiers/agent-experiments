## T8: readers

- **A reader is down and the file is not usable text** (not UTF-8, over 1 MB, not a regular file).
  Decided: `invalid_input`, and nothing is kept. These are refused before any reader is asked.
- **A reader is down and the text does not follow the layout.** Decided: it is kept like any other,
  since only the reader can tell. `receipt-retry` then lists it under `failed`.
- **Purchases read from receipts before this ticket.** Decided: their `reader` is `null`, because
  which way they came in was not recorded.
- **The amount on a `columns` item line.** Decided: it is the amount of the whole line, not of one
  unit.
- **`READERS_DOWN`.** Decided: spaces around a name are ignored, as are empty and unknown names.
  Names are case-sensitive.
