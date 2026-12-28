I added `line-release` and committed it as `d4b1611`. The type check is clean and all 70 tests pass, including the Postgres ones.

**What it does** (`src/core/rules.ts`):
- It takes a hand-assigned line and gives it wholly to the target of the earliest-added rule that fits. Undone rules are ignored. If no rule fits, the line is for nobody.
- It returns `conflict` for a line assigned by a rule, a line for nobody, or a line of an undone purchase. An unknown line is `not_found`.
- The old shares are kept, marked as replaced by `line-release`.

I added tests for these in `tests/rules.test.ts` and one in `tests/postgres.test.ts`, and updated decision records 0018 and 0020.

**Decisions for you to check:**
- **Split lines:** they count as assigned by hand, so releasing one replaces all its shares.
- **Released lines with no matching rule:** a later `rule-apply` can still assign them, like any other line for nobody.

**`QUESTIONS.md` is not in the commit.** Both decisions are written there, but your `.git/info/exclude` lists that file, so I didn't force it in. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.