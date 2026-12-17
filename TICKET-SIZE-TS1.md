# TS1: does one big ticket lose decisions that three smaller ones keep?

Spec: `queue/tests/050-TS1.md`. Harness: `harness/ch2/ticket_size.py` on the `ticket-size` branch.

## Predictions (copied unchanged from the spec, committed before the first run)

Written 2026-12-16, before any floor, ceiling or planned run. The answerer gate had been run once:
all four conditions failed it, on test lists that allowed too little. The lists were widened and the
recorded answers re-marked offline; the gate has not been run again.

1. All four answerer gates pass on the first run.
2. Every floor matches under 40% of its new-domain decisions.
3. Each single's ceiling matches at least 85%; the `all3` ceiling at least 75%.
4. Each single's planned mean closes at least 0.6 of its floor-to-ceiling gap.
5. `all3` planned mean is at least 5 of 40 below the three singles' planned means summed.
6. Most of that gap is in asking: `all3` surfaces fewer decisions than the singles summed, by at
   least half as many as it loses in matching.
7. No `all3` build stops at its session or cost limit.
8. Total spend is under $50.

## Results

**Status: stopped. The question was not answered.** The `all3` answerer gate failed, so by the spec's
stop rule only `cabins` ran. `all3`, `meals` and `budget` have no floor, ceiling or planned build. There is
no comparison of one big ticket with three small ones.

Run on 2026-12-17. $8.38 of the $80 cap. Numbers are from `runs/ticket-size-TS1/` and `runs/ch2-cabins/`
on the `ticket-size` branch.

| `cabins` (14 new-domain decisions) | Builds | Matched | Surfaced in the plan | Cost a unit | Wall a unit |
|---|---|---|---|---|---|
| `floor` (request only) | 1 | 0 | - | $0.57 | 317 s |
| `ceiling` (full record) | 1 | 14 | - | $0.80 | 441 s |
| planned, r1 | 1 | 7 | 12 | $1.66 | 782 s |
| planned, r2 | 1 | 7 | 10 | $1.70 | 795 s |
| planned, r3 | 1 | 7 | 12 | $1.68 | 847 s |

- Planned mean 7.0 of 14. Share of the floor-to-ceiling gap closed: 0.50 in each of the three.
- Base service: no regressions in any of the five builds (46 checks).
- No build hit its session or cost limit. No checks broken by infrastructure, no flips.
- Each planned run: 55 questions (40, then 15 more). The client's answers were 1,277, 930 and 1,109 words.
- Cross-domain decisions: none measured (`all3` did not run).
- 1-minute load average 1.45 to 4.43 on 16 cores.

### The gates

| Gate | Result |
|---|---|
| `cabins` | passed: 0 of 25 failed, three times |
| `all3` | **failed**: 1 of 99 in the first pass, 0 of 99 in the second and third |
| `meals`, `budget` | not run |

The one failure: asked whether a guest with no bed is left out of the meal count, the client stand-in said
the guest "still counts for meals and in the cost shares". The marker credited decision `B1`, which that test
did not allow (`runs/ticket-size-TS1/gates/all3.json`). The gate tests were not edited.

### After the fact: most of the planned gap is one mail-timing choice

This was not planned. It was decided after seeing the results, and it does not change any counted number.

All three planned builds send room mail only from some days before the trip. Each asker had asked about
mail timing and was told the client had not thought about it ("Your call"). No decision in the record says
when the mail goes, but the hidden checks expect it as soon as rooms are sorted. The `ceiling` builder
happened to choose that.

With that one default changed on a scratch copy of each build and the same checks rerun
(`runs/ticket-size-TS1/posthoc-mail-timing/`):

| Planned build | Counted | With immediate mail |
|---|---|---|
| r1 | 7 | 13 |
| r2 | 7 | 13 |
| r3 | 7 | 12 |

So the counted 7.0 and the share of 0.50 mostly measure a choice the client had left to the builder, not
decisions that planning lost. With immediate mail the mean would be 12.7 of 14 (share 0.90).
The `cabins` checks need fixing before they are used as a baseline again.

## Predictions checked

| # | Prediction | Verdict |
|---|---|---|
| 1 | All four answerer gates pass on the first run | **Wrong.** `all3` failed. `meals` and `budget` were not run. |
| 2 | Every floor matches under 40% | Held for `cabins` (0%). The other three floors were not run. |
| 3 | Each single's ceiling at least 85%; `all3` at least 75% | Held for `cabins` (100%). The rest not run. |
| 4 | Each single's planned mean closes at least 0.6 of its gap | **Wrong** for `cabins` (0.50) as counted. See the mail-timing note. The other singles not run. |
| 5 | `all3` at least 5 of 40 below the singles summed | Not tested. |
| 6 | Most of that gap is in asking | Not tested. |
| 7 | No `all3` build stops at its limit | Not tested. |
| 8 | Total spend under $50 | $8.38. True, but only because most of the test did not run. |

## Departures

- `meals` and `budget` were not run, and the `all3` builds were skipped by the harness, both under the stop
  rule. Only the first command of the run order was run, then `--summary-only`. It exited with code 3.
- The run took about an hour, not 6 to 10.
- The mail-timing rescore above is extra, after the fact, and used no model calls.

## Limits

- One domain only, with three planned builds and one floor and one ceiling. It says nothing about ticket size.
- The three planned counts are equal (7, 7, 7) largely because the same checks fail on the same choice.
  They are not 14 independent measurements: several checks need the room mail to arrive.
- The `all3` gate asks 99 questions three times and fails on any one miss. A test that large has many
  more chances to fail than a 25-question one, so this failure says little about the `all3` record.
- Known before the run: one question budget whatever the ticket size, a clean base service, and three
  repeats cannot show a gap under about 2 of 40.
