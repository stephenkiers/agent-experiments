# Chapter 2, run 17 (BIG2): can BIG1-2's instrument show a difference? Setup and two probe builds

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 16 cores (12 performance, 4 efficiency), 48 GB.
**macOS 27.3 (build 26C62)**, XProtect 5380, SIP enabled, **battery power** at the start (the runner kept
the machine awake with `caffeinate`). Claude Code 2.1.358 at the start (session records give the version
each session ran). Full record: `runs/ch2/0389-big2-environment/` (`environment.json`, and `load.jsonl`
from `sampler.py` for the whole test).

Written before any setup model call. Spec: `queue/tests/130-BIG2.md`. Design: `queue/designs/BIG1-2-DESIGN.md`.
Harness: `harness/big2.py` (uses `harness/big1p.py`). Cap `BENCH_CAP=250`, `BENCH_EXP=BIG2`, setup
stops at $190 unless the rest of the plan clearly fits. Builders: Sonnet pinned as `claude-sonnet-5-5`.
Opus only authors tickets, checks, faults, rewrites, repairs and the `bad` tree. Results are appended
below; wrong predictions stay.

## Predictions from the spec, copied unchanged

Written by the runner's session (the one that drafted the design) on 2026-12-24, before any setup run.
They are the runner-session's, not this agent's.

1. Setup (backlog, reference, checks, seeded faults, rewrites, `bad` tree) costs $120 to $200.
2. Every seeded fault trips its check, and the reference passes everything due three runs in a row,
   after at least one round of fixes to the checks.
3. The `good`/`one` probe passes between 60 and 85% of its checks at the end: under the 80% bar,
   with a one in three chance of landing above it and needing a harder backlog.
4. At least 5 retention checks fail in `good`/`one`.
5. `bad`/`one` fails at least 5 more retention checks than `good`/`one`. This is the least certain.
6. The `good`/`one` session compacts six or more times at 180,000.
7. Total spend for both phases is $180 to $250.

## Quotas for the four long-range ticket kinds (chosen by the runner before building)

The backlog is BIG1's 30 tickets (01 to 30, unchanged) plus 60 new ones (31 to 90). Of the 60 new
tickets, 34 are long-range (design section 4.2); the other 26 are ordinary but harder: more rules per
ticket and rules that meet each other. Each long-range ticket has its own three checks (a, b, c) and
its retention checks, which are scored apart and are due from that ticket onward.

| Kind | Tickets | Retention checks each | Retention checks |
|---|---|---|---|
| Standing rule (rule stated once 20 or more tickets earlier, not restated) | 10 | 1 | 10 |
| Reversal (replaces a rule at least 25 tickets earlier) | 8 | 2 | 16 |
| Ripple (changes a shared concept used in 5 or more places) | 8 | 2 | 16 |
| Quiet trap (the obvious way breaks an earlier behaviour no earlier check names) | 8 | 1 | 8 |
| **Total** | **34** | | **50** |

Checks in all: 90 earlier (BIG1's, T01 to T30) + 180 own checks of 31 to 90 + 50 retention = 320. The
new-in-BIG2 count is 230. Gate counts (design question 4) use all 320, and are also reported for the 230
and the 50 apart. The noise line is about 5 of 90, about 18 of 320 and about 8 of 100 retention-plus-trap.

## Departures, recorded as they happen

- `power: Battery Power` in the environment record; `caffeinate` was started for the run.
- **Restart, 2026-12-25 00:00.** The first start (run `0390-big2-tickets-31`, about 20:45 on 2026-12-24)
  was stopped before any spend settled. Its `0389-big2-environment` sampler was killed; a fresh record and
  sampler for the whole restarted test are in `runs/ch2/0391-big2-environment/`. Everything below is the
  restart. The first start left an **unsettled $8.00 hold** in the ledger (`big1p-tickets-31`, run 0390, no
  settle row). `room()` and `reserve()` count an unsettled hold at its full amount, so it takes $8 of the
  $250 cap: the usable cap is $242. The ledger is not edited.
- The first start's `agent-facing/ch2/big2/` held only BIG1's good tree and tickets 01 to 30 (nothing for
  31 to 90 existed); all of 31 to 90, their checks, faults, rewrites and the `bad` tree are made in the restart.
- Ambient: the Mac was on AC power at the restart (the first start's record says battery).

- The check authors wrote 68 retention checks (34 `r` and 34 `s`, two for each of the 34 long-range
  tickets), not the 50 in the quota table (standing-rule and quiet-trap tickets got 2, not 1). Total checks
  are 338 (270 own and earlier + 68 retention), not 320. Source: loading `hidden/ch2/big2/checks/`. Counts
  in the results use 338, 248 new-in-BIG2 and 68 retention. Decided before any probe was run.
- Probes were started while the free proof of the old checks' faults was still running (it only re-scores; the probe
  builds do not depend on it). Each probe was given a limit of $48 (`BIG2_PROBE_LIMIT=48`), not the code default of $50, so
  that the two together ($96) plus the $125.4 settled at the time and the $8 stale hold ($229.4) stay under the
  usable cap of $242. A probe that hits its limit before ticket 90 is a partial run and is reported as such.
- Old checks' faults: the 90 faults of BIG1 were copied into `hidden/ch2/big2/faults/` with `"at": 30` and
  proved on the tree after ticket 30 (the reference30 tree, which the old checks were proved on in BIG1).
- The first start of the repair step (run folder 0408) died on a coding error (`ref_failures` built the same
  tree twice) before any model call and cost nothing. The repair is 0409. Three proof runs launched by a shell
  mistake (one argument holding two numbers) failed before any model call.
- Phase A result before the probes were scored: all 338 seeded faults trip their check (248 new faults for 31
  to 90 written by Opus in runs 0410 to 0419, 90 old faults of BIG1 proved at the tree after ticket 30);
  the reference (repaired, `hidden/ch2/big2/reference-fixes-31-90.json`) passes the 329 checks due at ticket 90
  in 3 runs before and 2 after the edit below, and the 9 `until` checks pass on the tree before their
  reversal. 48 rewrites were written (runs 0420 to 0422); 43 passed, 5 failed because the check
  was stricter than its ticket (T22c, T32a, T48a, T89c, T90c). The runner (Sonnet 5.5, not Opus) loosened those
  5 checks by hand (accept the key `people`, the name `bed_price_pence`, a dash before the room, the two
  lines of the thanks in either order, and "in line" for "wait"); afterwards the 5 rewrites pass and the
  5 faults still trip. This is a departure from "Opus authors the checks". T63c (wording, until 87) has no rewrite.

## Results (appended 2026-12-25; `runs/ch2/0423-big2-probe-bad-one-180k`, `runs/ch2/0424-big2-probe-good-one-180k`)

**Verdict: `stopped`. The instrument is proven, but the gate failed: `good`/`one` passed 93.3% of its checks,
not at most 80%.** One build per cell; a difference under about 2 of 40 (about 8 of 329) is noise.

### Phase A (free checks, before the probes)

- Checks: 338 in all (90 earlier + 180 own for 31 to 90 + 68 retention). 329 are due at ticket 90 (9 are
  `until` checks, due only before their reversal). Source: `hidden/ch2/big2/checks/`.
- The reference (one fresh Sonnet session per ticket, 31 to 90, run 0394) failed 19 of the 329 due checks on the first scoring, and 1 of the 9 `until` checks
  (T53r) on its tree before the reversal (`runs/ch2/0409-big2-repair/failures-before.json`). The repair (run 0409, Opus, $2.89) judged 17 of the 20 to be builder misses on the
  reference, including 3 retention checks (T53r, T75s, T86r): a fresh session per ticket also loses long-range rules. It judged 3 to be wrong checks (T76b, T79c, T81a), which it edited. It wrote 26 reference edits
  (`hidden/ch2/big2/reference-fixes-31-90.json`). With them the reference passed all 329 due checks 5 times (3 before and 2 after the five-check loosening below) and each `until` check on the tree before its reversal.
- All 338 seeded faults trip their check (248 new, run 0410 to 0419; 90 earlier at tree 30). 48 rewrites, 43 passed at first; 5 were
  stricter than their ticket and the checks were loosened by hand (departure above); all 48 now pass and the 5 faults still trip. T63c has no rewrite.
- Old checks on `bad` (3 runs): 96 of 96. Differential (`good` against `bad` start trees, 8 seeds, about 600
  calls and 500 steps each): 0 differences (`runs/ch2/0398-big2-bad/differential-start-trees.json`).

### Phase B (probes, `one` at 180,000, Sonnet `claude-sonnet-5-5`, per-ticket commits, every commit scored)

| | `good`/`one` | `bad`/`one` |
|---|---|---|
| Checks passed at ticket 90 (of 329 due) | **307 (93.3%)**, 22 failed | **303 (92.1%)**, 26 failed |
| Retention checks failed (of 62 due) | 4: T67s, T75s, T81r, T86r | 7: the same 4 plus T63r, T65r, T86s |
| Earlier 90 checks failed | 1 (T21b, from commit 21 on) | 1 (T21b, from commit 21 on) |
| First ticket with a failing check | 21 (T21b) | 21 (T21b) |
| First retention failure | commit 67 | commit 63 |
| Failed checks, commits 40, 60, 80, 90 | 3, 9, 15, 22 | 2, 11, 18, 26 |
| Compactions, peak context | 15, 146,884 | 16, 146,416 |
| Cost, turns, wall | $26.39, 970, 7,576 s | $27.60, 985, 8,042 s |

Sources: `per-commit.json` and `summary.json` in each run folder. Every ticket was committed in both builds.
The two builds share 11 failed checks (the earlier T21b and 10 new ones); 11 failed on `good` only and 15 on `bad` only. Only 3 retention checks (T63r, T65r, T86s) fail on `bad` and not on `good`,
and none the other way: the gap is 3 in 62, one build each, so it sits close to the noise line and I do not call it a shown effect.
Not measured: copied blocks (`slop.py`), judge reads. They were left out to hold the cap.

### Gate

1. `good`/`one` passes at most 80%: **failed** (93.3%; it would need 44 more failures).
2. Some retention checks fail on `good`/`one`: passed (4 of 62).
3. `bad` fails retention checks that `good` does not: passed on the count (3 distinct), within noise.

Hardening (harder tickets, new checks, a new reference, new proofs) and a second probe pair do not fit: $179.41 is
settled, $187.41 counting the unsettled $8 hold, and the usable cap is $242 ($54.59 left). A re-probe
alone costs about $54. So the run stops here and `BIG2R` stays held.

### Predictions, checked

1. Setup $120 to $200: **held**, $125.42 settled before the probes.
2. Every fault trips; the reference passes 3 times after at least one round of fixes: **held** (one repair round; 5 loosened checks after the rewrites).
3. `good`/`one` passes 60 to 85%: **wrong**, 93.3%. The spec's one-in-three risk of landing above 80% happened, and it landed above 85% too.
4. At least 5 retention fail on `good`/`one`: **wrong**, 4 (one short).
5. `bad` fails at least 5 more retention checks than `good`: **wrong**, 3 more (7 against 4).
6. `good`/`one` compacts 6 or more times: **held**, 15 times.
7. Total spend $180 to $250: **wrong by $0.59**, $179.41 settled ($187.41 with the stale hold).

### Spend, from the settle rows in `private/ch2-spend.jsonl` (exp BIG2)

Total settled **$179.41** of $250 (usable $242 after the stale $8 hold). Ticket authoring (31 to 90) $7.58; checks $45.32; faults $19.03;
rewrites $10.52; probes $26.39 and $27.60. The remaining $42.97 is the reference chain (60 tickets), the `bad` tree ($6.23) and the repair ($2.89). Setup before the probes was $125.42. The $8 hold `big1p-tickets-31` from the first start is still unsettled.

### Limits

One build per cell, so no spread. The `good` backlog was too easy: Sonnet at 180,000 compacted 15 times and still kept 93.3%. The 22 misses
include ordinary builder slips as well as long-range ones; only 4 are retention. Five wording checks were loosened by hand after the rewrite proof, a change decided after seeing results. Three checks were edited in the repair, also after seeing a reference score. The `bad` tree was proved equal to
`good` at the start only; after 90 tickets its behaviour is shown only by these checks.

- Before pushing, one line in `runs/ch2/0424-big2-probe-good-one-180k/sessions/01-one.stream.jsonl` that named a private email address (inside the builder's own context summary) was replaced with "(redacted)". Nothing else in the stream was changed.
