# Questions for the person

## Clearing undone purchases when a year is closed (not built, needs your decision)

The ticket says closing a year clears its undone purchases out of the database, with their lines
and everything that belongs to them. ADR 0005 says no command removes a row for good. A ticket
does not overrule a record, so this part is not built and the record is unchanged. The rest of
`year-summary` is built.

What this means today: after closing, the undone purchases are still stored, `purchase-get` and
`undo-list` still show them, `redo` still brings them back, and `undone` still counts them.

To decide: (a) change ADR 0005 to allow this deletion; (b) keep the record and have closing mark
those purchases as removed, so they are unknown to commands but their rows stay (old rows still
pile up in the database); or (c) drop the clearing.

## What else should a closed year refuse?

The ticket names adding, assigning and splitting, so only those are refused. Returns, gift marks,
`undo`, `redo` and `duplicate-resolve` still work, so a closed year's summary can still change. In
particular, `redo` can bring a purchase back into a closed year.

## What does `rule-apply` do with a closed year?

It assigns lines, so it passes over the lines of closed years and does not count them. It does not
fail.

## A waiting receipt dated in a closed year

`receipt-retry` stops it waiting, keeps it with the reason, and lists it in `failed`. The other
receipts are still handled.

## Which years are accepted?

Any whole number, as the ticket says. The gift commands keep their own limit of 1900 to 2999.
