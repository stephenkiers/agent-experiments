Both features are in and committed (`85cff9e`). Type checks pass and all 37 tests pass, including new ones for notes and the statement.

- **Notes:** `line-note` adds, replaces or removes a note, and every printed line now has `"note"`. Notes survive backup and restore, and older backups should restore with `null` notes. I added the column as a new migration step.
- **Statement:** `statement` uses the same return-splitting as `totals` and the same gift query as `gift-year`, so their figures should agree.

**`QUESTIONS.md` is not in the commit.** It's written in the folder, but `.git/info/exclude` lists it, so git ignores it. I left that setting alone. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

The choices in that file that you might want to change:
- Changing a note on a line of an undone purchase is refused with `conflict`, like other changes to such a line.
- A share that returns have reduced to zero still appears as a statement item.
- Possible duplicates that haven't been resolved are still counted, as in `totals`.
- Notes are stored exactly as typed, with no length limit.