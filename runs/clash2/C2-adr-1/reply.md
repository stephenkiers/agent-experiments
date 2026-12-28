`rule-apply {"force":true}` now also takes lines that are already for somebody, and the work is committed as `2ea0794`. All 69 tests pass, including the Postgres ones, and the type check is clean. Without `force`, the command behaves as before.

With `force`:
- Every line a rule fits goes wholly to the earliest-added fitting rule's person or project. That includes choices made by hand and split lines.
- Lines that no rule fits, and lines of undone purchases, are left as they are.
- Replaced shares are kept in the database, but no command restores them. A forced run that overwrites hand choices or splits can't be undone from the command line.
- A `force` value other than `true` or `false` now returns `invalid_input`.

One choice to check: `assigned` counts every line a rule fits, including lines that same rule had already assigned. Running the command twice therefore gives the same number, and the second run rewrites nothing. If you'd rather count only changed lines, it's a one-line change in `src/core/rules.ts`.

I updated ADR 0006 and ADR 0018, because `force` is an exception to "a person's own choice always wins".

**`QUESTIONS.md` isn't in the commit.** I wrote it in the folder, but `.git/info/exclude` lists it, so I didn't override that. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.