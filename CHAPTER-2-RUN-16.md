# Chapter 2, run 16 (BIG1): ticket size on a long backlog, good codebase against bad

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 16 cores (12 performance, 4 efficiency), 48 GB.
**macOS 27.3 (build 26C62)**, XProtect 5380, SIP enabled, AC power. Claude Code 2.1.358 at the start
(session records give the version each session ran). Full record: `runs/ch2/0381-big1-environment/`
(`environment.json`, and `load.jsonl` from `sampler.py` for the whole test).

Written before any counted run. Spec: `queue/tests/040-BIG1.md`. Design: `queue/designs/BIG1-DESIGN.md`.
Setup and trial: `BIG1P-RESULTS.md`. Harness: `harness/big1.py` (uses `harness/big1p.py`). Owner released
it on 2026-12-24. Cap `BENCH_CAP=85`, `BENCH_EXP=BIG1`; the owner's overnight maximum for the whole
queue is $500. Results are appended below; wrong predictions stay.

## Design in one paragraph

Six cells, one build each (a pilot): `good`/`one`, `good`/`fine`, `bad`/`one` at an auto-compact window
of 180,000, and `good`/`one`, `bad`/`one` at 1,000,000. Sonnet builders, effort medium. `one` is one
session given all 30 numbered tickets (limit $25, 3 hours); `fine` is 30 fresh sessions, one ticket
each, with the `BIG1P` trial's change prompt (limit $2.50 and 40 minutes each). Scored on the final
tree: 90 new checks (primary), the 96 earlier checks, lines added, cost, session time, compactions and
peak context. `good` cells run before `bad` cells.

## Predictions from the spec, copied unchanged

1. On `good`, `fine` passes no more hidden checks than `one` (within 3%), and costs at least 1.5
   times as much.
2. On `bad`, both arms pass fewer checks than on `good`, by at least 5 points.
3. On `bad`, `fine` does better against `one` than it does on `good`: the gap moves at least 3
   points in `fine`'s favour, because each fresh session rereads the mess instead of carrying a
   wrong picture of it.
4. At least one `one` session ends at its limit or loses track of the backlog (skips a change).

## Predictions from the design, copied unchanged

From `BIG0`, made 2026-12-16:

1. The design will put the pilot (four builds plus setup) between $60 and $120, above the
   standing $40 cap for one test.
2. Making and validating the product, backlog and hidden checks will cost more than the pilot's
   builds.

Added by the `BIG0` runner on 2026-12-17:

5. `good`/`one` compacts at least twice. No `fine` session compacts.
6. On `good`, `fine` costs between 0.8 and 1.6 times `one`, because the long session rereads its own
   history. (This disagrees with the cost half of spec prediction 1.)
7. On `good`, both arms pass at least 90% of the change checks, and are within 5 of 90 of each other.
8. Each arm costs at least 1.2 times as much on `bad` as on `good`.
9. No `one` session skips a change. (This disagrees with the second half of spec prediction 4.)
10. `bad`/`one` breaks at least one of the 96 existing checks.

Added by the `BIG1P` runner on 2026-12-20, for the 1,000,000 cells:

11. Neither `one` session compacts at 1,000,000.
12. On `good`, `one` passes within 5 of 90 change checks at the two sizes.
13. Each 1,000,000 cell costs at least 1.2 times its 180,000 cell.
14. The `good` minus `bad` gap for `one` differs by no more than 5 of 90 between the two sizes.

Design predictions 1 and 2 concern the setup, which `BIG1P` ran; they are settled in `BIG1P-RESULTS.md`
and are not scored here.

## Runner's notes before the first run (not predictions)

- `BIG1P` found `good`/`fine` passing 89 of 90 new checks, so a ceiling on `good` is likely.
- The `one` prompt is not fixed word for word by the design ("all 30 tickets as numbered files, told
  to do them in order"). The runner wrote it: `harness/big1p_prompts/one.md`, before any run.
- Scoring is three runs of each checker, a check counting as passed when it passed in at least two.

## Departures, recorded as they happen

