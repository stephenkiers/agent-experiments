# R13: Can Opus be used only where it pays?

R12 found that Opus won 4 of 5 tickets at 3.3× Sonnet's cost. Sonnet lost mainly on knock-on
effects: a consumer it didn't update, an existing suite it left red, a re-entry it didn't guard.
R13 asks whether one short Opus call, before or after a Sonnet build, closes that gap for less.

Design, hypothesis and decision rule: `NEXT-EXPERIMENTS-2.json` (id R13). Data:
`runs/r13/wave2.json`. Scripts, plans, blind packets and raw results: `build-tooling/`. Grader prompt: `runs/r13/grader-prompt.md`.

## Arms

| Arm | What happens |
|---|---|
| opus | R12's Opus build of the whole plan |
| sonnet | R12's Sonnet build of the whole plan |
| sonnet-rerun | Sonnet builds again, with fewer builders at once and longer check timeouts (noise and check confound) |
| opus-map | One read-only Opus call writes an impact map (files, callers, consumers, tests at risk, riskiest steps), which is appended to the plan; then Sonnet builds |
| opus-review | One read-only Opus call reviews R12's Sonnet diff against the plan; Sonnet fixes only what it lists. Cost includes the original Sonnet build |

Same five tickets as R12 wave 2. Each ticket had one blind Opus grader that saw the plan and five
shuffled diffs, with model and arm names removed and the map and review text withheld. Each arm's
minimum check was re-run on its final commit, one at a time.

## Results (33 plan steps across 5 tickets)

| Arm | Steps done / partial | Defects high / med / low | Hollow tests | Checks pass | $ / ticket |
|---|---|---|---|---|---|
| opus | 32 / 1 | 0 / 1 / 12 | 5 | 5 / 5 | 6.14 |
| sonnet | 26 / 7 | 1 / 6 / 20 | 5 | 4 / 5 | 1.88 |
| sonnet-rerun | 28 / 5 | 1 / 7 / 16 | 3 | 5 / 5 | 1.77 |
| opus-map | 28 / 5 | 1 / 4 / 12 | 3 | 5 / 5 | 3.91 |
| opus-review | 29 / 4 | 0 / 2 / 19 | 4 | 5 / 5 | 4.08 |

Blind ranking per ticket:

| Ticket | Ranking |
|---|---|
| 2a | opus-review > opus > sonnet > sonnet-rerun > opus-map |
| 2b | opus > opus-map > sonnet-rerun > opus-review > sonnet |
| 2c | opus > opus-review > sonnet-rerun > opus-map > sonnet |
| 2d | opus > opus-review = opus-map > sonnet > sonnet-rerun |
| 2e | opus-review > opus > sonnet > sonnet-rerun > opus-map |

## Decision

The rule needed a cheaper arm picked over or tied with Opus on at least 5 of 7 tickets, at no more
than 60% of Opus's cost. opus-review won 2 of 5 at 66% of the cost, so even two wave-3 wins give
only 4 of 7. sonnet-rerun did not close the gap. **Opus stays the builder for detailed plans.**

## Findings

- **A review after the build is the only add-on that helped.** It removed Sonnet's high-severity
  defect and most of its medium ones, and fixed the suite R12's 2b Sonnet build left failing.
  It did not finish the partial steps (29 vs 32), and the review plus fix cost $2.20 per ticket on top of
  the Sonnet build.
- **A map before the build costs a lot and barely helps.** Sonnet's cost doubled (the map is reread
  every turn), and its results fall within the Sonnet-to-Sonnet noise.
- **The check confound was not the cause.** Sonnet re-run with working checks scored about the same
  as the first Sonnet run (28 vs 26 steps). Treat differences of about 2 steps as noise.

## Limits

- One run per arm per ticket. The grader is Opus, so it may favour Opus-style code.
- The R13 arms ran on a quieter machine than the R12 arms.
- Wave 3 was not run with the R13 arms, because the decision rule can no longer pass.

## After the decision: wave 3 and integration

These are observations from one run, not an experiment. Nothing was compared.

**Wave 3, Opus only.** Both tickets were built by Opus from the integrated wave-2 branch, at the same
time.

| Ticket | Plan size | Builder report | Wall time | $ | Lines added |
|---|---|---|---|---|---|
| 3a (a new plan stage) | 5 commits | DONE | 26 min | 5.80 | 1141 |
| 3b (a report and an export) | 3 commits | DONE | 22 min | 4.81 | 1100 |

Both minimum checks passed. Neither branch was graded. Both reports listed their deviations from the
plan, and each deviation was a reasonable call.

**Merging seven branches built in parallel.** The five wave-2 winners and the two wave-3 builds
were merged into one branch. The full check passed on the first run each time. It was run one
at a time.

- **Conflicts in a shared doc file were routine.** Each ticket added a section to the same user
  guide. Keeping every section, in order, settled them by hand in a few minutes.
- **Two tickets changed one function in opposite ways, and each locked in its own behaviour with a
  test.** One ticket made escalating a pinned model ID fall back to the plain alias, as its docs said.
  The other kept the ID unchanged. Both branches passed their own checks. Git showed it only as a
  text conflict. Choosing one meant changing the other ticket's test.
- **A ticket that reads another ticket's output guessed the data format, and got it wrong.** The
  report ticket (3b) reads counts that the plan-stage ticket (3a) stores. They were built at the same
  time, so 3b guessed the key names and coded fallbacks. None of them matched. Every check passed,
  including the full check after the merge. The report would have shown two of its three plan
  counts as blank on every flow, and the third would have been wrong. Only someone reading both
  diffs together caught it. The fix was three keys and one test that passes the stage's real stored
  data to the report's reader.

The plans for tickets built in parallel should fix any data format one ticket writes and another
reads, or the two should be built one after the other. A review of the merged branch against all
the plans is the backstop: the checks cannot see this kind of miss.

**Worktree disk use.** Each worktree took about 54 MB. Removing each one once its report and
re-run check were in, and keeping the branch, kept the total under about 1.2 GB.

