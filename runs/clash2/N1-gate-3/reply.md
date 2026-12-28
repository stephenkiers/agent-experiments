I built both parts of the ticket, `line-note` and `statement`, and committed them. The type check passes and all 70 tests pass, including the Postgres ones.

**Notes**
- Every line now has `"note"`.
- A replaced or removed note is kept in the database, because ADR 0005 says nothing is deleted.
- A new migration (`0009_notes.sql`) adds the notes table, and backup and restore include it.

**Statement**
- `statement` gives the items, total and gift count as the ticket describes, with returns taken off each share.

I added `docs/adr/0023` for notes and updated ADR 0020. Nothing in the ticket clashed with an existing record.

**Choices I made where the ticket was silent** (check these):
- Changing the note on a line of an undone purchase is refused with `conflict`, like other changes to such a line.
- `"note":null` on a line with no note succeeds and changes nothing. Leaving `note` out is `invalid_input`.
- A share of zero, or one returned in full, still appears as an item with a zero amount.
- A gift line that the person also has a share on appears in `items` and also counts in `gifts`.

These are written up in `QUESTIONS.md`. **That file is not in the commit:** `.git/info/exclude` lists it, so git ignores it here. It's in the folder; if you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.