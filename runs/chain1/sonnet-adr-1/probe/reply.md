Both `line-note` and `statement` from the ticket are built and committed. The type check passes and all 69 tests pass, including the new Postgres test for notes, statements and backup/restore.

- **Notes:** every line now has `"note"`. A replaced or removed note is kept in the database, like the other records here. A new migration, `0009_notes.sql`, adds the table, and backups include it.
- **Statement:** it uses the same return calculation as `totals` and the same gift rules as `gift-year`.
- **Existing test:** I added `note: null` to one expected line in `tests/split.test.ts`, since every line now carries that field.
- **Docs:** I added ADR 0023 for notes and statements, and added noting a line to the list in ADR 0020.

I wrote these choices to `QUESTIONS.md`, since the ticket left them open:

- Adding or removing a note on a line of an undone purchase is a `conflict`, as assigning and splitting already are.
- `"note":null` on a line with no note succeeds and changes nothing.
- Notes are stored exactly as typed, with no trimming.
- A share of zero still appears as a statement item.
- `purchase-search` doesn't search notes.