`rule-apply {"force":true}` now also takes lines that are already for somebody, and it's committed. All 67 tests pass, including the Postgres ones, and the type check is clean.

**How it behaves**
- A line that a rule fits becomes wholly for the earliest-added matching rule's person or project. This includes split lines and lines you assigned by hand.
- Lines that no rule fits stay as they are, and gift marks aren't touched.
- Without `force`, or with `force:false`, it works as before. Any other kind of value for `force` is `invalid_input`.
- Replaced assignments are kept in the database, but no command brings them back. A forced run therefore can't be undone from the command line, including for hand-made choices.

**Choices to check**
- **The count:** `assigned` includes lines that already belonged to the matching rule, so running the command twice gives the same number. I read "each such line that a rule fits" literally. If you only want changed lines counted, that's a small change.
- **Undone purchases:** their lines are left alone even with `force`, so `redo` brings back exactly what was there.

I updated decision records 0006 and 0018. The first said a person's own choice always wins, which is no longer true with `force`.

The questions and my decisions are in `QUESTIONS.md`. **It isn't in the commit**, because this repository's `.git/info/exclude` ignores it and I didn't override that. If you want it committed, run `git add -f QUESTIONS.md`.