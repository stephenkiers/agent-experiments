# Questions

## Tax and tip

1. **Setting a person's part of tax or tip by hand.** Product record P1 says a person can do this
   and that it stays. The ticket asks for no command for it. Decided: not built. Only the default,
   proportional split exists. Should a later ticket add it? When it does, hand-set parts will need
   to be stored, and it must be said what happens to them when `charge-set` changes the amount.
2. **Returns.** Should returning an item move its part of the tax or tip? Decided: no. The split
   follows the items as bought, and the whole tax and tip stay counted, since a return records only
   money given back on a line.
3. **Items that come to nothing.** A tip on items of 0.00 has no proportion to follow. Decided: it
   is unassigned.
4. **Duplicates.** The check compares totals, which now include tax and tip, so the same items with
   a different tip are not flagged. `charge-set` does not check again (ADR 0016: flagged when
   added). Is that wanted?
5. **`charge-set` with neither `tax` nor `tip`.** Decided: `invalid_input`.
