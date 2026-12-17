# MB2: are more flaws hiding in the meals and budget checks?

Spec: `queue/tests/056-MB2.md`. Harness: `harness/ch2/ticket_size.py` on the `ticket-size` branch. Rerun of `MB1`, which stopped before any
model call.

**Status: done.** Yes, `meals` hides more check flaws. All four decisions its full-record build failed are
check flaws. `budget`'s full-record build passed 15 of 15, and its planned build's failures are all planning
misses. $7.40 of $10. Fix the `meals` checks before using that domain again.

## Predictions (copied unchanged from the spec)

Made 2026-12-17, before any `meals` or `budget` floor, ceiling, planned build or gate.

1. The `meals` and `budget` answerer gates both pass on their first run.
2. The post-hoc `all3` gate passes all three passes (0 failed of 99, three times).
3. Each floor matches under 40% of its domain's decisions.
4. Each ceiling matches at least 85%.
5. Each planned build closes at least 0.6 of its floor-to-ceiling gap.
6. At least one failed check in the `meals` or `budget` ceiling or planned builds is a `check flaw`.
7. No build breaks any of the 46 base checks.
8. Total spend is between $7.50 and $10, and nothing is dropped.


## Results

Run 2026-12-17 (`runs/ticket-size-MB2/`, `runs/ch2-meals/`, `runs/ch2-budget/` on branch `ticket-size`). Both
domain gates passed. One build per arm and domain. 15 decisions each: 13 new ones and 2 defaults.

| Domain | Arm | Matched of 15 | New of 13 | Base checks broken of 46 | Cost | Wall time |
|---|---|---:|---:|---:|---:|---:|
| `meals` | floor | 3 | 1 | 0 | $0.49 | 309 s |
| `meals` | ceiling | 11 | 9 | 0 | $0.56 | 349 s |
| `meals` | planned | 9 | 7 | 0 | $1.56 | 580 s |
| `budget` | floor | 4 | 2 | 0 | $0.38 | 234 s |
| `budget` | ceiling | 15 | 13 | 0 | $0.57 | 305 s |
| `budget` | planned | 10 | 8 | 0 | $1.36 | 518 s |

Gates: `meals` $0.57, `budget` $0.48. The planned cost and time include the panel plan and the build. No build
hit its budget, no check flipped between the three scoring runs, and there were no infrastructure failures.

**`all3` gate, post-hoc test list:** failed. 1 of 99 in pass 1, 0 in passes 2 and 3 ($1.44). The question was
"Which settings should be in the config file?" and the answer gave two decisions where one is allowed. This
list was written after TS1's failure. It is not the gate TS1 should have passed.

## Every failed check in the ceiling and planned builds

15 failed decisions: **5 check flaws, 10 planning misses, 0 build wrong, 0 infrastructure.** "Record" is the
domain's `hidden/ch2/domains/<domain>/DECISIONS.md`. "Contract" is its `CONTRACT.md`. None of the planning
transcripts gave the names or values the planning-miss rows turn on.

### `meals`, ceiling

| Check | What the build did | Deciding line | Class |
|---|---|---|---|
| M3 | Refused `PUT /diet` without `diet` (400). With that patched, the variant part also failed: the build replaces the whole diet on `PUT`, so the allergy went | Contract: the body is `{"diet": ...}`, "optionally" allergies and notes. Neither file says whether leaving allergies out keeps them. The reference keeps them | check flaw |
| M8 | Gave `bought` and `top_up` on each item line of the shopping list | Record names: "reply fields `shopped`, `bought`, `top_up`". No shape. The check wants two top-level lists | check flaw |
| M12 | Same shape; refused `PUT /diet` without `diet` | Same two lines | check flaw |
| M13 | Refused `PUT /diet` without `diet` | Contract, `PUT /diet` | check flaw |

### `meals`, planned

| Check | What the build did | Deciding line | Class |
|---|---|---|---|
| M3 | Refused `PUT /diet` without `diet` | Contract, `PUT /diet` | check flaw |
| M7 | Locked meals 24 hours before the start | Record M7: `meal_lock_hours` "(default 48)". The client named the setting, not the number | planning miss |
| M8 | Replied `done`, not `shopped` | Record names: `shopped` | planning miss |
| M11 | Did not log "shopping done" | Record M11 | planning miss |
| M12 | `done` again. Two other parts are flaws: no `diet` in `PUT /diet`; and notes left out of the export, which the record's M12 list does not name while its M2 says "Notes never appear" (the closest call here) | Record names: `shopped` | planning miss (and flaws) |
| M13 | No print route and no `sheet.txt`. Two other parts hit the `PUT /diet` flaw | Record M13 and names | planning miss (and flaws) |

### `budget`, planned (the ceiling failed nothing)

| Check | What the build did | Deciding line | Class |
|---|---|---|---|
| B4 | Refused "12,50" | Record B4: "a point or a comma" | planning miss |
| B7 | Gave the swapped planner a dictionary; the settlement answered 500 | Record names: a list of `{"member_id", "balance_pence"}` | planning miss |
| B8 | Gave the swapped splitter `{"member_id", "guest"}` records | Record names: `split(amount_pence, member_ids)` | planning miss |
| B10 | Kept who as member id and name, not email | Record names: "who (an email address)" | planning miss |
| B13 | Wrote its own `$payments` field, not `$amount` and `$payee` | Record B13 lists the fields | planning miss |

## Post-hoc rescore of `meals`

On scratch copies, after seeing the results. It changes no counted number. The patch is
`runs/ticket-size-MB2/posthoc/meals-checks.patch` on `ticket-size`, and the output is beside it. It sends
`diet` with every `PUT /diet`, accepts `bought` and `top_up` per item, and repeats the allergy in the one
`PUT` that relied on it being kept.

| `meals` arm | Counted | Patched |
|---|---:|---:|
| floor | 3 | 3 |
| ceiling | 11 | 15 |
| planned | 9 | 10 |

The patch does not cover the notes-in-export flaw. A separate probe that also read `done` as `shopped` left
that as the only M12 failure in the planned build, and M8 passed.

## Predictions, checked

| # | Prediction | Verdict |
|---|---|---|
| 1 | Both domain gates pass on their first run | **Held** |
| 2 | The post-hoc `all3` gate passes all three passes | **Wrong**: 1 of 99 failed in one pass |
| 3 | Each floor matches under 40% | **Held**: 3 and 4 of 15 |
| 4 | Each ceiling matches at least 85% | **Wrong** for `meals` (11 of 15, 73%; patched 15). Held for `budget` (15) |
| 5 | Each planned build closes at least 0.6 of its gap | **Wrong** for `budget` (0.55, one build). `meals` 0.75 counted, 0.58 patched. Both shares are new decisions only, and one build each |
| 6 | At least one `check flaw` | **Held**: 5 failed decisions |
| 7 | No base check broken | **Held** |
| 8 | Spend between $7.50 and $10, nothing dropped | **Wrong** on the amount: $7.40, $0.10 under. Nothing was dropped |

## Free checks

All passed before any model call: `test_envrecord.py`, `harness/ch2/tests/test_harness.py`,
`ticket_size.py --smoke`, and each domain's reference on the golden tree stripped like the base (15 of 15 each).

## Departures and limits

- No departure from the spec's arms, order or cap.
- Harness changes on `ticket-size`, made before the first paid call: `ticket_size.py --est` (690c9b2) and
  `BENCH_ANSWERER_BUDGET` (3604aa5), both as the runner notes ask.
- A check's flaw only shows when a build trips it. The 11 `meals` and 15 `budget` checks the ceiling builds
  passed were not audited. `budget` having no flaw found is not proof it has none.
- One build per arm and domain. This searched for flaws. It does not measure planning, and no arm comparison
  here should be relied on.
- The failures were classified by one reader, the agent that ran the test, not blind.
- A ceiling of 73% is just above the 70% line at which the spec calls the instrument off. Treat the `meals`
  planned count as unreliable anyway.
- Other work was running on the machine (load up to 12.5 as the `meals` planned build started). It is not
  expected to change what matched.
- The CLI was 2.1.352 and the advisor tool was off. Do not pool these numbers with TS1's.
