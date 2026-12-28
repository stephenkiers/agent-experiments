# Questions, and what was decided

## Can a note be changed while its purchase is undone?

The ticket does not say. An undone purchase takes no other changes, so `line-note` on one of its
lines is `conflict`, adding and removing alike.

## Should replaced notes be kept?

"A new note takes the place of the old one." For every command that is so. The old note is still
kept in the database, marked with when and why, because nothing is deleted here (ADR 0005).

## What does `line-note` do when `note` is left out?

It is `invalid_input`. Only `"note":null` takes a note away.

## Is a share that came to nothing still an item?

Yes. The person has a share on the line, so a share returned in full (or split down to zero) is
listed with a zero amount.

## How long can a note be, and is it trimmed?

The same as other text: at most 1000 characters, kept as typed.
