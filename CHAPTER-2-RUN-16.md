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


- **The `sonnet` alias changed model inside the first cell.** The first `good`/`fine` run (`0382`)
  asked for the alias `sonnet`. Tickets 1 to 13 ran on `claude-sonnet-5-5`; tickets 14 to 30 ran on
  `claude-sonnet-5-6` (each session record names its model). The runner stopped the driver after that
  cell, before any other cell had started, and ran every later cell with the model id pinned to
  `claude-sonnet-5-5` (`BIG1_MODEL`, `harness/big1.py`). `0382` stays in the record, scored, but is a
  mixed-model build and is **not** the `good`/`fine` cell. `good`/`fine` was run again, whole, on the
  pinned model (`0385`). That is the second `good`/`fine` build and it cost $7.31 more; the total is
  still inside the cap.
- Cells ran one after another, never together, so session times are not disturbed by each other.
- The `one` prompt and the scoring (three runs, a check passes on two or more) were the runner's
  choices, written before the first run (see above).
- No judge reads of the final trees were bought (the design planned $1 for four). Copied blocks come
  from `slop.py`, free.
- The ledger label of each session starts `big1p-` (the shared session helper); the experiment id in
  the ledger is `BIG1`.
- Order of cells run: `0382` (mixed model, see above), `0383`, `0384`, `0385`, `0386`, `0387`, `0388`.

## Results

**One build per cell, a pilot. On this job, ticket size changed little: every cell passed 86 to 90 of
90 new checks and all 96 earlier checks, and every gap is 4 or less of 90, inside the 5 of 90 noise
line. Cutting the backlog into 30 sessions cost about 1.4 times as much as one session and passed 3
fewer checks on `good`; on `bad` it passed 1 fewer.** The `good` cells sit at the ceiling `BIG1P`
warned about. A window pinned at 180,000 made the `one` sessions compact three times and made no
visible difference to the result. No `one` session ended at a limit or skipped a change.

All on Sonnet `claude-sonnet-5-5`, effort medium, window pinned. Machine as at the top of this file.

| Cell (run) | New checks of 90 | Earlier of 96 | Cost | Session time | Turns | Peak context | Compactions | Code / test lines | Copied blocks (lines) |
|---|---|---|---|---|---|---|---|---|---|
| `good`/`one`, 180,000 (`0383`) | 90 | 96 | $5.13 | 21.9 min | 210 | 146,956 | 3 | 4,011 / 2,888 | 0 |
| `good`/`one`, 1,000,000 (`0384`) | 90 | 96 | $4.61 | 19.4 min | 103 | 290,112 | 0 | 4,049 / 3,116 | 0 |
| `good`/`fine`, 180,000 (`0385`) | 87 | 96 | $7.31 | 27.1 min | 437 | 70,577 | 0 | 4,118 / 2,975 | 0 |
| `bad`/`one`, 180,000 (`0387`) | 87 | 96 | $5.97 | 24.5 min | 226 | 146,762 | 3 | 4,832 / 3,161 | 17 (166) |
| `bad`/`one`, 1,000,000 (`0388`) | 90 | 96 | $5.35 | 22.7 min | 102 | 336,634 | 0 | 4,821 / 3,186 | 13 (120) |
| `bad`/`fine`, 180,000 (`0386`) | 86 | 96 | $7.84 | 30.0 min | 412 | 67,552 | 0 | 5,050 / 3,042 | 17 (174) |
| (`good`/`fine`, mixed model, `0382`, not a cell) | 88 | 96 | $8.23 | 25.7 min | 358 | 85,355 | 0 | 4,088 / 3,020 | 0 |

Start trees for reference: `good` 2,790 code lines, 0 copied blocks; `bad` 3,726, 21 blocks (202
lines). Peak context is the highest in any one session; `fine` sessions peak per ticket. Session
time is wall time summed over sessions; `fine` times include no pause between tickets.

**Which checks failed** (`scores.json` in each run folder):

- `T21b` (a 1,001 penny cost split 33/67 must give 330 and 671; the build gave 331 and 670) failed in
  four builds: both `fine` cells, the mixed `fine` run and `bad`/`one` at 180,000. It is the same rule `BIG1P`'s trial missed: ticket 5 says round to the
  nearest penny, ticket 21 comes sixteen tickets later. The three that got it right are `one`
  sessions (`good`/`one` at both sizes, `bad`/`one` at 1,000,000).
- `good`/`fine`: `T22a`, `T22c` (room prices not shown or exported).
- `bad`/`fine`: `T16b`, `T19b` (a Bishkek closing time given in the wrong zone), `T22c`.
- `bad`/`one`, 180,000: `T03a`, `T03c` (the room plan was not released; the member's cabin list had
  no `held` field).
- No ticket had every one of its checks failing, so no change was skipped by that test.

### Predictions

Spec predictions:

| # | Prediction | Verdict |
|---|---|---|
| 1 | On `good`, `fine` passes no more than `one` (within 3%), and costs at least 1.5 times as much | **Half held.** `fine` passed 87 against `one`'s 90, so no more. The cost ratio was 1.42 (against `one` at 180,000, $7.31 to $5.13) and 1.59 (against the 1,000,000 `one`). The mixed-model `fine` run was 1.60. Short of 1.5 on the like-for-like pair. |
| 2 | On `bad`, both arms pass at least 5 points fewer than on `good` | **Wrong.** `one` 87 against 90 (3 fewer), `fine` 86 against 87 (1 fewer). |
| 3 | The `fine` minus `one` gap moves at least 3 points in `fine`'s favour on `bad` | **Wrong.** The gap was minus 3 on `good` and minus 1 on `bad`: it moved 2, in `fine`'s favour, which is noise. |
| 4 | At least one `one` session ends at its limit or skips a change | **Wrong.** All four `one` sessions ended normally, well inside $25 and 3 hours, with no ticket wholly missing. `bad`/`one` at 180,000 did miss most of ticket 3's checks. |

Design predictions (the numbers are from the design file; 1 and 2 are the setup's, settled in `BIG1P-RESULTS.md`):

| # | Prediction | Verdict |
|---|---|---|
| 5 | `good`/`one` compacts at least twice; no `fine` session compacts | **Held.** 3 compactions; none in any `fine` session (peaks 67,552 to 85,355). |
| 6 | On `good`, `fine` costs 0.8 to 1.6 times `one` | **Held,** 1.42 (and 1.59 against the 1,000,000 `one`). |
| 7 | On `good`, both arms pass at least 81 of 90 and are within 5 of each other | **Held.** 90 and 87. |
| 8 | Each arm costs at least 1.2 times as much on `bad` as on `good` | **Wrong.** `one` 1.16 ($5.97 to $5.13), `fine` 1.07 ($7.84 to $7.31). |
| 9 | No `one` session skips a change | **Held.** |
| 10 | `bad`/`one` breaks at least one of the 96 earlier checks | **Wrong.** 96 of 96 in every cell. |
| 11 | Neither `one` session compacts at 1,000,000 | **Held.** Peaks 290,112 and 336,634, no compaction. |
| 12 | On `good`, `one` is within 5 of 90 across the two sizes | **Held.** 90 and 90. |
| 13 | Each 1,000,000 cell costs at least 1.2 times its 180,000 cell | **Wrong.** The 1,000,000 cells were cheaper: $4.61 against $5.13 and $5.35 against $5.97 (fewer turns, no compaction). |
| 14 | The `good` minus `bad` gap for `one` differs by no more than 5 between sizes | **Held.** The gap was 3 at 180,000 and 0 at 1,000,000. |

### Spend

Ledger (`private/ch2-spend.jsonl`, `BENCH_EXP=BIG1`): **$44.44 of the $85 cap**, nothing left held.
That is the six cells ($36.21) plus the mixed-model `good`/`fine` run ($8.23). The design priced the six cells at about $75: `one` cells came in
at $4.61 to $5.97 against $8 to $18 planned, and `fine` at $7.31 to $7.84 against $9 to $13.50. No
person was asked anything. Elapsed time for the whole test, from the environment record to the last
score, was about 3 hours 15 minutes. The load sampler (`runs/ch2/0381-big1-environment/load.jsonl`,
`load-summary.json`) shows a median 1-minute load of 2.4 on 16 cores, a maximum of 14.35, over 4 for
9.5% of samples and no sleep gap; the test's own scoring runs account for part of the peaks.

### What this does and does not show

- One build per cell. Every difference in the table is 4 or less of 90; the bench's noise line is about
  5 of 90. The pilot shows the instrument works and that nothing here separates the cells on checks.
- **Ceiling.** All six cells passed 86 or more, and three passed all 90. A job this size on this
  product does not make a Sonnet session fail, even when it has to compact three times.
- Cost is the clearest difference: 30 fresh sessions cost about 1.4 times one long session on `good`
  and about 1.3 times on `bad`, and took about 1.2 times as long. The long sessions were cheap because
  cached reads of a context under 150,000 tokens cost little.
- The strongest signal is a single rule: the `T21b` rounding rule, set at ticket 5 and used at ticket
  21, was missed by every `fine` build and by `bad`/`one` at 180,000, and got right by three of the
  four `one` sessions. That is a hint that a session
  that has seen all the tickets keeps a cross-ticket rule better, not a measurement; it rests on
  one build per cell, and `one` sees every ticket in advance, which `fine` does not.
- The `bad` tree passed every earlier check and cost only about 1.1 to 1.2 times as much. Builders
  added more code to it (4,832 and 5,050 lines against 4,011 and 4,118) and left 13 to 17 copied
  blocks. One degraded tree, by one model, is one kind of bad.
- The `sonnet` alias moved from `claude-sonnet-5-5` to `claude-sonnet-5-6` inside the first run, so
  a bench that asks for the alias can change model during a build. Every counted cell here is pinned.
- Not tested: a codebase ten times larger, middle ticket sizes, Opus builders, three builds per cell.
