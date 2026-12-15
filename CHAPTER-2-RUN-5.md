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

All 35 round 5 runs and the five same-day `panel` runs completed. Decisions surfaced of 40, strict
client, five repeats each.

| Arm | Mean | Repeats | Against same-day panel (30.8) | Cost a run | Words the client read | Seconds |
|---|---|---|---|---|---|---|
| `panel`, earlier day | 28.8 | 30, 28, 26, 30, 30 | -2.0 | $0.81 | 1605 | 224 |
| `panel`, same day (6 to 10) | 30.8 | 32, 30, 30, 32, 30 | 0 | $0.82 | | |
| `lens2` | 21.0 | 21, 22, 20, 21, 21 | -9.8 | $0.47 | 1013 | 118 |
| `lens3` | 24.4 | 24, 26, 21, 27, 24 | -6.4 | $0.59 | 1284 | 156 |
| `lens7` | 33.0 | 31, 35, 35, 32, 32 | +2.2 | $1.04 | 2132 | 323 |
| `gapseat` | 33.8 | 33, 35, 36, 31, 34 | +3.0 | $0.98 | 2092 | 297 |
| `gapseat_odd` | 31.6 | 32, 33, 33, 31, 29 | +0.8 | $0.94 | 1965 | 283 |
| `futurelens` | 30.0 | 30, 31, 27, 32, 30 | -0.8 | $0.82 | 1769 | 238 |
| `futurelens_plus` | 32.2 | 33, 32, 34, 30, 32 | +1.4 | $0.98 | 1976 | 304 |

The standing rule treats a difference under about 2 of 40 as noise.

### The baseline check

Prediction: fresh `panel` averages 30 to 32, and most of the apparent gain shrinks. Result: 30.8.
Held. The baseline moved up 2.0 between days with nothing changed in the arm. The fresh runs also
asked fewer first-round questions (33 to 37, against 40 in the earlier runs), so something outside
the arm's text differs between the days; the cause was not found. Every comparison below uses 30.8.

### Predictions against results

| Prediction | Result | Verdict |
|---|---|---|
| `lens2` 23 to 25 | 21.0 | Missed, low |
| `lens3` 26 to 27 | 24.4 | Missed, low |
| `lens7` 28 to 30, no gain over panel | 33.0, +2.2 over same-day panel | Missed; a small gain, just past noise |
| `gapseat` within 1.5 of panel | +3.0 | Missed |
| `gapseat` fifth seat surfaces 0.5 to 1.5 alone | 2.2 | Above |
| `gapseat_odd` about 1 above `gapseat` | 2.2 below | Missed, wrong direction |
| `gapseat_odd` fifth seat surfaces 1.5 to 2.5 alone | 3.0 | Above |
| `futurelens` within 1.5 of panel | -0.8 | Held |
| `futurelens` raises S4 in 3 or more of 5 | 5 of 5 | Held |
| `futurelens` raises S2 in 2 or more of 5 | 0 of 5 | Missed |
| `futurelens_plus` within 1.5 of panel | +1.4 | Held (missed against the old baseline) |
| `futurelens_plus` raises S4 in 3 or more, S2 in 2 or more | 4 and 2 | Held |

### Readings

1. Fewer lenses cost a lot. Two lenses lose about 10 decisions and three lose about 6. Four is the
   smallest panel tested that reaches 30.
2. More seats add a little. Going from four to seven lenses gains 2.2 for 28% more cost and 33%
   more for the client to read. One extra seat told to look for what the others miss gains 3.0,
   the largest gain in the round, for 20% more cost.
3. The extra seat works when it sees the first four seats' questions (`gapseat`, +3.0) and gains
   nothing measurable when it is only given an unusual viewpoint (`gapseat_odd`, +0.8), although the
   unusual seat surfaces more decisions alone (3.0 against 2.2). Surfacing alone and lifting the
   total are different things.
4. Swapping a seat for a two-years-ahead seat changes which decisions surface, not how many
   (`futurelens`, -0.8; S4 in 5 of 5 runs against 1 of 5 for `panel`). Adding it as a fifth seat is
   inside noise (+1.4).
5. Decision S2 was raised in at most 2 of 5 runs by every arm. No lens tested finds it reliably.

### Cautions

- The 2.0 day-to-day move in an unchanged arm is as large as most effects here. Only `gapseat`
  clears it with room; `lens7` barely does.
- The same-day baseline has five runs and so does each arm. One product (`signup`), one client
  setting.
- The baseline check was added after seeing results (flagged above).
- `gapseat` was designed after seeing which decisions earlier rounds missed.
