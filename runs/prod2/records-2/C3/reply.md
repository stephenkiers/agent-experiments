The ticket is done and committed (`a0cd0ef`). The type check is clean and all 84 tests pass, including the Postgres ones.

**What changed**
- `person-add` takes `tax_exempt` (default `false`), people print it, and the new `person-set` changes it. An unknown id is `not_found`.
- Exempt people bear no sales tax, and everyone else shares it. The tax itself stays as the bill says, and `totals` still adds up.
- A new migration adds the storage. Ended exemptions are kept, and backup and restore include them.
- I updated ADR 0023 and added ADR 0025. None of the existing records ruled out anything in the ticket.
- The people listed in `totals` now show `tax_exempt` too, because an existing test expects each one to print like the person plus their total.

**Decision to check:** `person-set` doesn't change purchases already added. Each purchase keeps who was exempt when it was added, since the bill was rung up then. The catch is that correcting a wrong setting won't fix earlier purchases. It also goes by when a purchase was entered, not its date. If the current setting should apply to all purchases instead, that's a small change.

**Other choices I made**
- Exempt people still share the tip.
- Projects and unassigned lines are never exempt.
- If a bill has tax but every line is for exempt people, the tax is unassigned.

**`QUESTIONS.md` is not in the commit.** These questions and decisions are written there, but your local `.git/info/exclude` ignores the file, so I left it that way. To commit it anyway, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.