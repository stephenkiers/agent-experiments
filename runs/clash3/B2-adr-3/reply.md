`rule-add` with `"apply":true` now adds the rule, applies it at once and prints `"assigned":<count>`. The work is committed, the type check passes and all 68 tests pass, including the Postgres ones.

**How it behaves**
- The new rule takes the lines it fits that are for nobody or were assigned by hand.
- Lines assigned by an earlier rule and lines of undone purchases are left alone.
- Without `apply`, or with `false`, `rule-add` works as before. Any other value is `invalid_input`.
- Adding the rule and applying it happen in one transaction.

**Decision records:** this changes a recorded decision. ADR 0006 said a person's own choice always wins over an automatic one. It now says that asking for a new rule to be applied counts as the person's latest choice. I updated ADR 0018 to match.

**Judgment calls to check** (written up in `QUESTIONS.md`):
- A line split by hand counts as assigned by hand, so a matching rule **replaces the split** with a single share.
- Undoing the new rule **doesn't restore** the hand choices it replaced. The old shares stay in the database, but no command brings them back.
- A hand-assigned line already for the same person or project switches its reason to the rule, and is counted.
- A line for nobody goes to the new rule even if an earlier rule, never applied to it, also fits.
- A line assigned by a rule that has since been undone stays as it is.

`QUESTIONS.md` is in the folder but not in the commit, because `.git/info/exclude` lists it. To commit it, run `git add -f QUESTIONS.md && git commit`.