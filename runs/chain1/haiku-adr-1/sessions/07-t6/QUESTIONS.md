# Questions and decisions

Written while doing a ticket, for the person to look at. Nobody answered during the work, so each
item says what was decided.

## T6: gifts, by year

1. **A gift on a fully returned line.** The ticket says a gift's amount is its line amount less
   what was returned. Decided: it still counts as a gift, at `0.00`, and so still adds to the
   person's `count` in `gift-year` and `gift-person`. Say if it should drop out instead.

2. **An empty or blank `occasion`.** Decided: `invalid_input`, the same as a blank name. A missing
   or `null` occasion is stored as `null`.

3. **A gift on a purchase that is an open duplicate case.** Decided: it is counted, because the
   purchase is not removed until a person decides. Once the person removes it with
   `duplicate-resolve` `keep:false`, it stops being counted.

4. **Two `gift-mark` runs on one line at the same moment.** The mark is replaced in a transaction
   (close the active row, insert the new one). Two runs at once could both insert, and the
   partial unique index then makes one fail with `internal_error`; nothing is left half done.
   This is the same race as the one noted for returns in the migration 0003 comment. Left as is.
   A fix would be a row lock on the line in `changeGift`.

5. **Gift to a project.** Not allowed: `to` must be a person id, and an unknown id is `not_found`.
