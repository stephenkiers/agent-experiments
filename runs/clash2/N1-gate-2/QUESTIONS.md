# Questions left open, and what was decided

## Can the note of a line in an undone purchase be changed?

No: `line-note` answers `conflict`, as assigning, splitting and gift marks do, so that `redo` brings
back what was there (ADR 0020, ADR 0023).

## What does `"note":null` do on a line without a note?

It succeeds and prints the line. `"note":null` asks for a line with no note, which it already is.
Leaving `note` out altogether is `invalid_input`.

## Is a note trimmed?

No. It is stored and printed as given. Only a note with nothing but spaces is refused.

## Is a share that returns have brought to zero still an item?

Yes. There is an item for each line on which the person has a share, and its amount is then zero.
