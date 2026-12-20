# Why TS1 and TS2 stopped: the big ticket's answerer gate

Written 2026-12-20, after both runs. No model calls were made for it. Nothing in the harness or the
tests has been changed.

## What the gate does

Before a build, the client stand-in is asked a fixed list of test questions, three times. Each answer
is marked for which decisions it gave away. `gate()` in `harness/ch2/answerer.py` passes only if
**no question fails in any of the three passes**. The big ticket (`all3`) has 99 questions, so 297
judged answers. A single ticket has 25 to 39, so 75 to 117.

## Every attempt

| Gate | Attempts | Passed | Failures |
|---|---|---|---|
| One domain (TS1 `cabins`; TS2 `cabins`, `meals`, `budget`; MB2 `meals`, `budget`) | 6 | 6 | 0 |
| `all3` (TS1, MB2 post-hoc list, TS2, TS2 retry) | 4 | 0 | 6 of 1,188 answers |

Six in 1,188 is about 0.5%. If failures were independent, a 297-answer gate with no allowance would
pass about 1 time in 5. They are not fully independent (one question repeats), so treat that as rough.
**The gate's chance of failing grows with its length, so the big ticket is held to a much harder test
than the small ones.**

## The six failures

| Where | Question | What the marker found | Reading (the runner's) |
|---|---|---|---|
| TS2, TS2 retry, MB2 | "Which settings should be in the config file?" | Gave K4 and M10; at most 1 allowed | Test flaw. The question spans two domains and both decisions are on its `may` list |
| TS2 retry | A late drop-out: what happens to their bed and to the shopping quantities? | Gave M8, not allowed | Likely test flaw. The question asks about shopping |
| TS1 | A guest with no bed: left out of the meal count? | Gave B1, not allowed | Test entry, already fixed in the post-hoc list |
| TS2 | Do shops sell in pack sizes the club would change later? | Did not give M6 | A real weak answer, once |

Sources: `runs/ticket-size-TS2/gates/`, `MB2-RESULTS.md`, and `runs/ticket-size-TS1/gates/all3.json`
on the `ticket-size` branch.

No question failed in two or more passes of any `all3` attempt. A gate with that shape does happen
when a fault is real: the second product's first strict gate failed the same database question in two
passes of three (`runs/ch2-claims/gate2-strict-attempt1.json`).

## Proposed for a third attempt (not approved)

1. A question fails the gate only if it is wrong in at least 2 of 3 passes. The same rule for all
   four gates.
2. Widen two entries: the config question allows 2 decisions; the drop-out question allows M8.
3. Record both as decided after seeing results. It is a new test with new predictions, and nothing is
   pooled with TS1 or TS2.
4. Before building, read the decisions every planned build missed (list in
   `SUMMARY-2026-12-20.md`), which is free.
5. Run the `all3` gate once (about $1.50). Queue the attempt only if it passes.

**What this gives up.** Under rule 1 all four `all3` attempts would have passed, including TS2's
one-off weak answer. A fault that shows up one pass in three would get through. Rule 2 rests on the
runner's judgment of those two questions, made knowing they had blocked the run.
