I added `line-release` and committed it. All 68 tests pass, including the Postgres one, and the type check is clean.

**What it does** (`src/core/rules.ts`):
- It takes the hand assignment off the line and gives the whole line to the person or project of the earliest rule that fits, skipping undone rules. If no rule fits, the line is for nobody.
- A line assigned by a rule, a line for nobody, or a line of an undone purchase gives `conflict`. An unknown line gives `not_found`.
- The old shares are kept and marked as replaced by `line-release`. Gift marks and returns stay as they were.

**Decisions for you to check:**
- **Split lines:** a line split by hand counts as assigned by hand, so releasing it replaces the whole split.
- **Decision record:** `docs/adr/0018` said rules apply only when a purchase is added or on `rule-apply`. I read this ticket as adding a third case rather than going against the record, so I built it and updated the record.

**`QUESTIONS.md` isn't in the commit.** Both decisions are written there, but this repository's `.git/info/exclude` tells git to ignore that file, and I didn't override it. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.