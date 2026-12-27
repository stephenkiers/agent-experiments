The merge of t2, t3 and t4 into `main` is committed (`0222b05`). The engine type-checks, and all 41 tests pass on three consecutive runs.

**What I did**
- Merged t2 (line-split) and t4 (search and count) first. t2 fast-forwarded, and t4 merged cleanly.
- Merged t3 (returns and duplicates), which conflicted with both. I kept every feature from all three branches in `src/engine.ts` and `src/schema.ts`.
- The conflicts had real semantic overlap, so I checked each one rather than picking a side:
  - `line-assign` now returns the reloaded line. Before, it would have printed `NaN` for `returned`, because the update no longer selected returns.
  - Returns on a split line come off its shares.
- Smoke-tested `./bin/engine` against the command contract: `migrate` prints `{"ok":true}`, a bad command exits 1 with the error JSON, and a bad input is `invalid_input`.

**Test changes you should check**
- `tests/split.test.ts`: two exact-match expectations now include `"returned": "0.00"`, because every line now carries that field.
- `tests/search.test.ts`: the "no filter" test compared the whole shared database, which other test files change in parallel. It now compares only its own currency. This is the same fix t3 already made in the CLI test.

**Open choices (in `QUESTIONS.md`)**
- How returns on a split line should be spread across its shares. I went in share order, capped at each share. If the returns ticket says proportional, that needs changing in `totals`.
- `QUESTIONS.md` is listed in `.git/info/exclude`, so it is on disk but not committed. I didn't change that exclude, so decide whether it should be tracked.

The sandbox blocked an npm registry request during `npm test`. The tests did not need it, so nothing was affected.