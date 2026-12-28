I added both `line-note` and `statement`, and committed them as `8f23169`. The type check passes and all 69 tests pass, including a new one against real Postgres that restores notes from a backup.

**Notes**
- Every line now has a `note` field.
- A replaced or removed note is kept in the database, because the project's decision records say nothing is deleted.
- This needed one new migration, `0009_line_notes.sql`.

**Statement**
- Each share is shown after returns, worked out the same way `totals` does it.
- Gifts follow the `gift-year` rules and are listed separately from items.

I found nothing in the ticket that clashes with a decision record. I added record 0023 for notes and updated record 0020, which covers undone purchases. I also added `note` to the expected line in one older test that compares the whole line.

**Choices the ticket left open**, also written in `QUESTIONS.md`:
- Changing the note on a line of an undone purchase returns `conflict`, as assigning or splitting it does.
- `"note":null` on a line with no note succeeds and changes nothing.
- Notes are stored exactly as typed, without trimming spaces.
- A share that returns have brought to zero still appears as an item, with a zero amount.

`QUESTIONS.md` is not in the commit: your local `.git/info/exclude` ignores it, so I left it as a file in the folder.