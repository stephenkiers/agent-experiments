I built the returns and duplicates part of TICKET.md and committed it on branch `t3` as `01a569e`. All 34 tests pass, including the Postgres run, and the typecheck is clean.

**What changed**
- **Returns:** `return-add` works as specified. A line's returns can't exceed its amount (`conflict`), and an amount of zero or less is `invalid_input`. Lines and purchases now show `returned`, and `totals` takes returns off the owner or unassigned.
- **Duplicates:** `purchase-add` (and `receipt-read`) still adds a look-alike purchase but sets `duplicate_of` to the earliest match. `duplicate-list` and `duplicate-resolve` work as specified. `keep=false` marks the purchase removed rather than deleting it.
- **Storage:** new migration `0002-returns-and-duplicates.sql`. The existing `0001` is untouched.
- **Records:** ADR 0014 (returns) and ADR 0015 (duplicates) added.

**Checked end to end against Postgres**
I ran the CLI in a throwaway schema, then dropped it. The return rules, totals, duplicate listing, resolving and removal all gave the answers the ticket describes.

**Choices I made**
- "Earliest" copy means first added, not earliest date.
- A removed purchase gives `not_found` for `purchase-get`, `return-add` and `line-assign`.
- A line has at most one owner (ADR 0011), so a return comes off that owner whole. I did not build the multi-share cent-rounding rule, since no line can have several shares yet.
- `return-add` requires `date`.

**Needs your attention**
- **QUESTIONS.md is not committed.** `.git/info/exclude` in this checkout ignores it. I left that setting alone and did not force-add the file. It is on disk with nine questions and decisions. Remove that exclude line if you want it in git.
- **Known race:** two `return-add` or `purchase-add` runs at the same moment can both pass their checks. Fixing it needs a row lock; I noted it in QUESTIONS.md rather than building it.
- **`npm test` and `npm run typecheck`** triggered a network request the sandbox blocked. I ran the same commands directly with `node --import tsx --test` and `node node_modules/typescript/bin/tsc --noEmit`.