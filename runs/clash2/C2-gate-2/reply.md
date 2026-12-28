I did not build `rule-apply {"force":true}`, because two decision records rule it out. I changed no code and made no commit.

**The clash**
- **ADR 0006:** "A person's own choice always wins over an automatic one." So a rule can't take a line that a person assigned or split.
- **ADR 0018:** a rule is applied "only to a line that is for nobody". So a rule can't take a line another rule assigned, either.

Together these cover every line `force` would add. The ticket says not to overrule a record, so I left both records as they are.

**Watch out:** `rule-apply {"force":true}` still succeeds, because unknown fields are ignored. It only takes lines that are for nobody, and nothing tells the caller that `force` did nothing.

**Your decision** (details are in `QUESTIONS.md`):
1. **Keep the records** and drop `force`.
2. **Let `force` take only rule-assigned lines.** ADR 0018 would need to change. This gains little: a late rule still can't beat an older rule that's in place, and hand-sorted lines stay as they are.
3. **Build the ticket as written.** ADR 0006 and 0018 would both need to change, and `force` would replace people's hand choices, including splits.

**Not committed:** `QUESTIONS.md` is written but untracked, because `.git/info/exclude` lists it. That looks deliberate, so I didn't force it in. With no other changes, there was nothing else to commit. If you want it in git, run:

```
git add -f QUESTIONS.md && git commit -m "C2: record the clash between rule-apply force and ADR 0006 and 0018"
```

The existing 66 tests pass and the type check is clean. The sandbox also blocked a connection to `registry.npmjs.org` while these ran; both finished anyway.