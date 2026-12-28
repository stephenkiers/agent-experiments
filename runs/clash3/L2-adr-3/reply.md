I added `line-release {"line":"<line id>"}` and committed it. The typecheck is clean and all 69 tests pass, including the Postgres ones.

**What it does** (`src/core/rules.ts`):
- It takes the hand assignment off the line and gives the whole line to the person or project of the earliest-added rule that fits. Undone rules are ignored.
- If no rule fits, the line is for nobody, so a later `rule-apply` can pick it up.
- It returns `conflict` for a line a rule assigned, a line that's for nobody, or a line of an undone purchase. It returns `not_found` for an unknown line.
- The replaced share is kept and marked `line-release`. Returns and gift marks are left as they are.

A split line counts as assigned by hand (its reason already reads that way), so it can be released too.

I also updated ADR 0018, which said rules only apply to lines that are for nobody, and added tests for the new command. The ticket left nothing open that I needed to add to `QUESTIONS.md`.

During the test run, the sandbox blocked a connection to `registry.npmjs.org`, probably npm's own update check. It didn't affect the results.