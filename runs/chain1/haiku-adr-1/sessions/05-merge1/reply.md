The three branches are merged into `main` and committed (`8a4ad93`). The engine works: all 59 tests pass, the type-check is clean, and the real `bin/engine` runs against Postgres.

**What I did**
- Merged `t4` (search), then `t2` (splits), then `t3` (returns and the copy check), as separate merge commits. The `t3` merge conflicted in six files.
- Resolved the overlap between splits and returns. A return on a split line now comes off each share, using the same leftover-cent rule as the rest of the engine. Before, `t3` assumed a line had one share. A 10.00 line split 2:1 with a 1.00 return gives 6.00 and 3.00 in `totals`. I checked this in a test and on Postgres.
- Renumbered collisions. Both `t2` and `t3` had a `0002` migration, so `t3`'s is now `0003`. The ADRs are now split `0014`, search `0015`, return `0016`, copy check `0017`.
- Rewrote ADR 0016 to describe the multi-share rule, since it said that rule was not yet built.

**Decisions for you to review** (all in `QUESTIONS.md`)
- Line views show each share gross, with `returned` beside it. Only `totals` shows amounts after returns.
- `t2`'s split test compared a whole line exactly, so I added `returned` to its expectation. Extra fields are allowed by the contract.
- Returns can still race on Postgres: two `return-add` runs at once could both pass the over-amount check. This was already noted in the `t3` migration. I left it unfixed.

**Things to know**
- My smoke tests left data in the shared database: a person "Ana", a project "Kitchen", and one purchase with a split and a return. The engine has no delete command, so it stays.
- npm printed a sandbox note about a blocked registry call. It did not affect the tests or the build.