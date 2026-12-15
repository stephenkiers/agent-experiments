# Chapter 2, round 6: Haiku builds from a complete record

Experiment N6 of `NEXT-EXPERIMENTS.json`. Written before any run of this round.

Question: once the decisions are written down, can a cheaper model (Haiku) build as well as Sonnet,
and does one Sonnet pass afterwards close whatever gap is left?

## Design

Stage 2 (builds), signup product, three repeats per arm. Runner: `harness/ch2/n6.py`.

| Arm | Baseline | Change |
|---|---|---|
| `ceiling_haiku` | `ceiling` (Sonnet, full decision record: 40, 40, 40) | The builder is Haiku. |
| `ceiling_haiku_fix` | `ceiling_haiku` | One new Sonnet session reads the record and the code and fixes what does not match. |
| `names_haiku` | `panelnames` (Sonnet, record from asking plus corrections: 34, 36, 34) | The builder is Haiku. |
| `names_haiku_fix` | `names_haiku` | The same Sonnet fix session. |

Choices fixed in advance:

- The `names` arms reuse the stored record of each `panelnames` build (repeat 1, 2, 3 use the
  `ANSWERS.md` of runs 0078, 0079, 0080). Nothing is asked again, so only the builder differs.
- Each fix session starts from a copy of one Haiku build, so every fix result is paired with the
  build it started from. That is six Haiku builds and six fix sessions, not twelve builds.
- The fix session is a new session, not a resumed one: it has only the record and the code.
- No session sees a hidden check or a result. The fix prompt is in `n6.py`.
- Measures: decisions matched of 40, the blind judge's four scores (each 1 to 5), cost, wall time,
  lines of code, and what the fix session changed.

## Limits

- The Sonnet baselines were built on earlier days. Round 5 found the asking baseline moved by 2
  points between days; no same-day Sonnet build is run here.
- Three repeats, one product. Differences under about 2 of 40 are noise.
- The fix session is Sonnet reading Haiku's code. A Sonnet fix session on a Sonnet build is not
  run, so a gain from the fix cannot be split into "second look" and "better model".
- Cost of the fix arms is the Haiku build plus the fix session; the judge's cost is left out of
  cost comparisons because every arm pays it.

## Predictions

Sonnet reference: `ceiling` 40.0, about $1.12 and 380 seconds a build; `panelnames` 34.7.

1. `ceiling_haiku`: 35 to 38. The misses are mostly particular cases (C) and error handling (E).
2. `names_haiku`: 30 to 33.
3. `ceiling_haiku_fix`: recovers at least half of the gap; ends at 38 to 40.
4. `names_haiku_fix`: adds 0 to 2. Most of that gap is in the record, not the build.
5. A Haiku build costs under half a Sonnet build (under $0.55) and takes under 300 seconds.
6. Haiku plus the fix session costs more than a Sonnet build alone.
7. The judge scores Haiku builds at least 1 point lower in total (of 20) than Sonnet builds
   (Sonnet `ceiling` builds scored 14 to 15).
