# flow3 vs build agent (cowboy) A/B

Started 2026-12-11. Log: `ab.jsonl` in this folder, one JSON row per event.

## A pair

- One small real ticket, written narrow enough that both arms start from the same issue text.
- Both arms branch from the same origin/main commit (`base` on the F start row).
- Arm F: `python3 -m scripts.flow3 run <issue> --detach`. Arm C: `/cowboy-coder` from a plan I write; my planning time counts against C.
- Cards: I answer only mechanical ones (retry a transient failure, confirm a passing check). Every judgment card goes to the human as a numbered question. Count both.

## Measures per arm

- Time: wall clock start to ready-for-merge; human touches (cards answered by the human, plus my interventions); check and queue minutes.
- Cost: flow3 cost from `status`; cowboy cost from its run's usage if available, else note "not measured".
- Quality: blind Opus judge on the issue plus two diffs labeled X/Y (random), scores against acceptance and picks a winner; the same fixed reviewer pass on both diffs (count of real findings); minimum check result; lines changed.
- Escapes, after merge: follow-ups or fixes traced back to the winner.

## After a pair

- Only the winner gets a PR; the human decides the merge. The loser's branch stays local.
- Every flow3 stop or card that flow3 should have handled itself becomes a ticket, fixed by build agents first.
- Confounds to note per pair (and per trio below): concurrent load on the check queue, different start times, which arm had more context.

## Builder comparison (round 1 of HYPOTHESES.md)

Three arms per ticket, all from the same base sha, started together so they share the check-queue load:

- **C** — `/cowboy-coder` from my plan file (`<home>/.claude/plans/<n>-*.md`, passes `plan-check`).
- **H** — `h_arm.sh <issue> <same plan file> <base sha>`: headless `/implement-with-haiku`, full pipeline, in its own
  local clone under `h-runs/<issue>/` with push blocked and GitHub tokens replaced. Asks take the recommended option
  and are listed in its report.
- **F** — `python3 -m scripts.flow3 run <issue> --detach`. It plans from the issue itself (confound: different plan).
  Cards: I answer only mechanical ones; judgment cards go to the human.

Cost: C via `transcript_cost.py <worktree> --since <start>` (my planning not counted), H via `result.json`
(`total_cost_usd`), F via `flow3 status --json` (and `flow3 stats` once #942 lands). Also record, per arm: wall time,
gates G1–G5 and rubric S1–S8 (RUBRIC.md), test lines added and test seconds, cards (mechanical / judgment), human
minutes. Blind Opus judges get the issue and three diffs labeled X/Y/Z at random (labels saved to `<n>-labels.txt`).
Only the winner gets a PR. One `"event": "builder"` row per arm in `ab.jsonl`.

Concurrency: at most 2–3 agents at once, so one ticket's trio at a time (C + H + F = 3).
