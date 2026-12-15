# Chapter 2, round 5: how many lenses, a gap-finder seat, a two-years-ahead lens

Experiments N2, N3 and N4 of `NEXT-EXPERIMENTS.json`, the three that need only Claude and only the
asking stage. Written before any run of this round.

## Design

Stage 1 only (asking, nothing built), signup product, strict client simulator, Sonnet askers, five
repeats per arm. The client answers at most 40 questions and 15 follow-ups in every arm. Baseline:
`panel`, five one-line viewpoints, 28.8 of 40 over five repeats (round 3).

| Arm | Experiment | Change against `panel` |
|---|---|---|
| `lens2` | N2 | Only the first two viewpoints: product; security and privacy. |
| `lens3` | N2 | Only the first three: adds operations. |
| `lens7` | N2 | Two more viewpoints: running and support; unusual cases. |
| `gapseat` | N3 | Four viewpoints ask apart (the end user is dropped). Their lists are merged. A fifth asker with no viewpoint sees the merged list and writes only what is missing. All five lists are then merged. |
| `gapseat_odd` | N3 | As `gapseat`; the fifth asker is also told to come at it from an unusual angle (outside dependencies, running it over time, data leaving the system). |
| `futurelens` | N4 | `design for change` is replaced by "the next two years: what must still be possible in two years without rebuilding it". |
| `futurelens_plus` | N4 | That viewpoint is added as a sixth asker. |

Choices fixed in advance:

- Viewpoints are dropped in the reverse of the order they were written in round 1, not by results.
- `futurelens` replaces `design for change` because it is the closest in meaning.
- In the follow-up round the gap-seat arms use the four viewpoints plus one plain asker.

## Limits

- The two extra viewpoints of `lens7`, the unusual angle of `gapseat_odd` and the two-years lens were
  written by an experimenter who has seen which decisions earlier arms missed (edge cases, export,
  swappable sign-in). Each is worded generally, but none is blind.
- N4 in the experiment list compares against build arms. This round measures asking only: whether
  S2 (swappable sign-in) and S4 (export) are surfaced. In the five `panel` runs S2 was surfaced once
  and S4 once.
- One product. Differences under about 2 of 40 are noise at five repeats.
- The gap-seat arms use one more merge call than `panel`.

## Predictions

Reference points: one asker 20.3, two plain askers 21.2, five plain askers 24.0, `panel` 28.8.

1. `lens2`: 23 to 25.
2. `lens3`: 26 to 27.
3. `lens7`: 28 to 30, no real gain over `panel`.
4. `gapseat`: within 1.5 of `panel`. The fifth seat surfaces 0.5 to 1.5 decisions alone per run.
5. `gapseat_odd`: about 1 above `gapseat`. Its fifth seat surfaces 1.5 to 2.5 alone per run.
6. `futurelens`: total within 1.5 of `panel`. S4 surfaced in at least 3 of 5 runs, S2 in at least 2.
7. `futurelens_plus`: total within 1.5 of `panel`. S4 in at least 3 of 5 runs, S2 in at least 2.

## A check added after the first results (flagged)

Every round 5 arm was compared with five `panel` runs from round 3, made on an earlier day. In the
round 5 runs the same unchanged askers surfaced more than they did in those runs (the `design for
change` asker: 9.2 decisions a run in `panel`, 12.6 to 15.0 in the round 5 arms that kept it). So the
baseline may have moved between days. Before reading any result, five fresh `panel` repeats (6 to 10)
are run with nothing changed (`lens_baseline.py`). This check was decided after seeing the round 5
numbers, so it is not blind.

Prediction, written before the check: the fresh `panel` runs average 30 to 32, above the old 28.8,
and most of the apparent gain of the round 5 arms shrinks.

## Results

To be added.
