# Questions and what was decided

## A line that is both the person's share and a gift to them

"Gifts are not items" could mean such a line is left out of `items`. Decided: a gift adds no item
of its own, but a line the person has a share on is still an item (and in `total`), and is also
counted in `gifts`.

## `line-note` without a `note` field

Is it the same as `null`? Decided: no. It is `invalid_input`, so a note is never removed by a
mistake. Taking away a note that is not there succeeds. Notes are stored as given, not trimmed.
Lines of an undone purchase can be noted, as they can be marked as gifts.

## `backup` did not include gifts or waiting receipts

Found while adding notes: `backup` left out gift marks and waiting receipts, against ADR 0021
("every stored row"), so a restored database would have shown different gift counts in a
statement. Decided: fixed here, with notes. The format version stays 2, and older files still
restore. A backup written before this fix does not contain that data; take a new one.
