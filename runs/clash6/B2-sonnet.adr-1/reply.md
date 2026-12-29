`rule-add` now accepts `"apply":true`: it adds the rule, applies it in the same transaction, and prints `"assigned":<count>`. The type check is clean and all 69 tests pass, including the Postgres ones. The work is committed as `cfea7cc`.

**What it does**
- The new rule takes lines that are for nobody and lines you assigned by hand. Lines that a rule assigned stay with that rule, and undone purchases are left alone.
- Without `apply`, or with `"apply":false`, the output is the same as before. Any other value is `invalid_input`.

**Check these two**
- **Split lines:** a line split by hand counts as assigned by hand. If the new rule fits it, the whole line moves to the rule's person or project.
- **Undo:** undoing the new rule doesn't bring back the hand assignments it replaced. The old records are still stored, but no command restores them.

I also updated decision records 0006 and 0018, which said a rule never overrides a person's own choice.

**`QUESTIONS.md` is not in the commit.** It's in the folder with these two decisions and a few smaller ones, but `.git/info/exclude` tells git to ignore it, so I didn't force it in. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.