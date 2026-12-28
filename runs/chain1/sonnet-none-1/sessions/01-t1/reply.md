I built the engine with every command in the ticket and committed it (`d1a418a`). All 11 tests pass and the type check is clean, including on a fresh copy of the commit (using this folder's `node_modules`).

**What's there**
- `./bin/engine` handles `migrate`, people and projects, purchases, `line-assign`, `totals` and `receipt-read`, with no build step.
- Amounts are calculated as whole cents, so nothing gets rounded. A command that fails changes nothing.
- Receipt readers are kept separate (`src/readers/`), so you can add more layouts later.
- `npm test` covers the logic and also runs the real command line against Postgres, in a temporary schema that it drops afterwards.

**Things to check**
- **`QUESTIONS.md` isn't in the commit.** Your `.git/info/exclude` lists it, so I left it on disk only. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add open questions"`.
- **Node version:** `TOOLBOX.md` says Node 24, but this machine has Node 22. I tested only on 22.
- **An extra error code:** database faults, such as an unreachable database or `migrate` not having been run, print `internal_error`. The contract has no code for these.

**Judgement calls you might change** (these and a few others are in `QUESTIONS.md`):
- `"007.98"` is accepted and printed as `"7.98"`.
- `null` for `person` or `project` is rejected, so it can't unassign a line by accident.
- Amounts are limited to 18 digits before the decimal point.