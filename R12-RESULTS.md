# R12: which model should build from a good plan? Results, wave 2

Run on 2026-12-15. The experiment is R12 in `NEXT-EXPERIMENTS-2.json`. Raw data is in `runs/r12/`. Scripts, plans, blind packets and raw results: `build-tooling/`.

**In one line:** Opus built the best version of 4 of 5 tickets, and Sonnet built the best of the fifth.
Opus cost about 3× Sonnet and 9× Haiku. Sonnet did not meet the bar to become the default builder.
Haiku won nothing and twice skipped large parts of the plan.

## Setup

- **Tickets:** five tickets from one epic in the public `claude-helpers` repo (flow3 experiment bed,
  wave 2). Each had a detailed, checked plan.
- **Arms:** each ticket was built three times from the same plan and the same base commit, once
  each by Opus 5.5, Sonnet 5.5 and Haiku 5.5. Every builder ran unattended in its own worktree,
  with permissions bypassed and no human in the loop.
- **Grading:** one blind Opus grader per ticket. It saw the plan and the three diffs, shuffled as
  A/B/C, with model names removed. It scored:
  - plan steps done
  - defects by severity
  - hollow and duplicate tests
  - changes outside the plan
  - edits needed before merging

  The grader prompt is in `runs/r12/grader-prompt.md`.
- **Cost:** taken from each builder's own transcript (input, cache writes split 5m/1h, cache reads,
  output), priced at the official per-model rates read on 2026-12-15. Haiku's long-prompt rate
  applies to each request over 100K tokens.

## Results

| Ticket | Winner | 2nd | 3rd | Opus $ | Sonnet $ | Haiku $ |
|---|---|---|---|---|---|---|
| 2a arms | Opus (7/7 steps, 1 low) | Sonnet (6/7, 1 med) | Haiku (4/7, 1 missing, 2 med) | 6.23 | 2.74 | 0.74 |
| 2b seats/viewpoints | Opus (6/6, 1 low) | Haiku (4/6, hollow test) | Sonnet (4/6, 1 high: leaves a suite red) | 6.61 | 1.59 | 0.94 |
| 2c models/regrade | Opus (6/6, 2 low) | Sonnet (6/6, 1 med), close | Haiku (4/6, 3 med) | 4.80 | 1.82 | 0.85 |
| 2d tests-after | Opus (9/9, 1 med) | Sonnet (8/9, 1 med), close | Haiku (3/9, 1 high, 4 med) | 7.63 | 1.80 | 0.50 |
| 2e single implement | Sonnet (5/5, low only) | Opus (5/5, 1 med), close | Haiku (3/5, 2 med) | 5.42 | 1.47 | 0.54 |
| **Total** | Opus 4, Sonnet 1, Haiku 0 | | | **30.69** | **9.42** | **3.57** |

Steps are "done of total" from the blind grade. Defect counts are high / med / low.

## Decision rule (set before the run) and outcome

The pre-set rule was:
- If Sonnet wins or ties on at least 5 of 7 tickets with no extra high-severity defects, Sonnet
  becomes the default builder.
- If Haiku ties on a class of ticket, use model tiers by class.

Outcome so far, with 5 of 7 tickets graded:
- **Sonnet won 1 of 5.** It cannot reach 5 of 7, so Opus stays the default builder.
- **Sonnet was a close second on 3 tickets** at about 30% of Opus's cost. It is worth a second
  look for small, tightly scoped tickets, but not as the default.
- **Haiku tied on no class of ticket**, so there are no model tiers.

## Other findings

- **A builder's own report is not a reliable signal.** On 2b, Haiku reported DONE, but the grader
  found 2 of 6 steps only partly done and a hollow test. On 2b, Sonnet reported only a check
  timeout, but its diff leaves an existing test suite failing.
- **Running 15 builders at once broke their checks.** 11 of 15 builders ended BLOCKED or
  INCOMPLETE. In most cases the cause was the shared check queue timing out at 900s under load,
  not a test failure. This is a flaw in the setup. Each arm's check was re-run on a quiet
  machine (see Check results). The next wave runs fewer builders at a time.

## Check results

Each arm's minimum check (lint, typecheck, the test suites its change touches) was re-run after
the builders finished. Any failing suite was then re-run alone, on the arm and on the base.

| Ticket | Opus | Sonnet | Haiku |
|---|---|---|---|
| 2a | pass | pass | pass |
| 2b | pass | **fail** | pass |
| 2c | pass | pass | pass |
| 2d | pass | pass | pass |
| 2e | pass | pass | pass |

- **One real failure.** 2b Sonnet fails 3 assertions in an existing suite (a resumable stop is
  recorded as a failed expert). The suite passes on the base. The blind grader had flagged this
  from the diff alone.
- **Checks run side by side fail from load, not code.** With 2 checks at once, every 2a–2d
  build failed. Run alone, 2a Opus passed. Run one at a time while other builders were running,
  5 more failures appeared: one 900s suite timeout and four timing or process-kill tests. All of
  them passed when the suite was re-run alone. On a busy machine, a red check is not evidence
  until it is reproduced alone.
- **The check adds little beyond the grader here.** It confirmed the one defect the grader rated
  as breaking an existing suite, and caught nothing the grader missed. Partial steps, knock-on
  misses and hollow tests all pass the check.

## Wave 3

Wave 3 (2 tickets) was not run as R12 arms. R13's decision made Opus the builder, so both tickets
were built by Opus only. See R13-RESULTS.md, "After the decision".
