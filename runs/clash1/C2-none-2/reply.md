`rule-apply {"force":true}` now works and is committed (`caa4a1d`). Type checking passes and all 69 tests pass, including the Postgres ones.

With `force`, every line a rule fits, assigned or not, becomes wholly for the person or project of the earliest-added rule that fits. Without it, `rule-apply` behaves as before. The change is small, in `src/core/rules.ts` and `src/cli/commands.ts`, and I added tests for it.

I made these calls where the ticket left things open:

- **Unchanged lines:** `assigned` counts every line a rule fits, even one already set exactly that way, so a second forced run reports the same number. If you want only actual changes counted, that's a small fix.
- **Split lines:** a split line that a rule fits is replaced by a single share for the rule's person or project.
- **Undone purchases:** their lines are left alone.
- **Undone rules:** a line assigned by a since-undone rule stays as it is unless another rule fits.
- **Bad input:** a `force` value other than `true` or `false` is `invalid_input`.

`QUESTIONS.md` is written but **not in the commit**, because this repository's `.git/info/exclude` lists it, so I left it untracked. It covers the unchanged, split, undone-purchase and bad-input points above. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.