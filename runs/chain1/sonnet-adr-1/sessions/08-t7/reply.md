`undo`, `redo`, `undo-list`, `backup` and `restore` are in and committed (`6d3d6bf`). Purchases now show `undone`, and `purchase-list` accepts `include_undone`. The type check is clean and all 46 tests pass, none skipped, including a Postgres test that backs up, wipes the schema, restores and compares the output.

These are the choices I made where the ticket didn't say. They're also in `QUESTIONS.md`:

- **Lines on an undone purchase:** assigning, splitting or returning them is `conflict`, so `redo` brings back exactly what was there.
- **Redoing a return:** it's `conflict` if the amount has since been returned again and no longer fits the line.
- **Duplicate flags:** while either purchase is undone, the flag is hidden and can't be resolved. This stops you discarding the only copy that still counts.
- **`why`:** an empty or blank string is `invalid_input`; leave it out to give no reason.
- **Backup versions:** a backup from a newer engine is refused. Older ones are meant to restore, though none exist yet, so that path is untested.

Two limits to know about:

- **Backup size:** the whole backup is held in memory, so it tops out at a few hundred megabytes.
- **Backup integrity:** the checksum in the file catches damage or truncation, but not deliberate forgery.

I added two decision records for undo and backup (`docs/adr/0019` and `0020`) and updated four existing ones.

The sandbox blocked an attempt to reach `registry.npmjs.org` while I ran `npx`. Nothing needed it.