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

## Results

All twelve runs completed (0199 to 0210). Spend: $10.29 of the $40 cap. Every Haiku build session ran
on Haiku and every fix session on Sonnet (checked in each session record).

| Arm | Matched of 40 | Mean | Build cost | Build seconds | Lines of code | Judge (of 20) |
|---|---|---|---|---|---|---|
| `ceiling` (Sonnet, earlier day) | 40, 40, 40 | 40.0 | $0.90 | 380 | 1830 | 14.7 |
| `ceiling_haiku` | 39, 39, 39 | 39.0 | $0.74 | 829 | 2453 | 14.0 |
| `ceiling_haiku_fix` | 39, 39, 39 | 39.0 | +$0.38 | +115 | 2455 | 15.0 |
| `panelnames` (Sonnet, earlier day) | 34, 36, 34 | 34.7 | $0.96 | 397 | 1833 | 14.7 |
| `names_haiku` | 35, 37, 34 | 35.3 | $0.67 | 1021 | 2496 | 14.0 |
| `names_haiku_fix` | 35, 37, 34 | 35.3 | +$0.67 | +224 | 2497 | 14.3 |

Build cost and seconds are the builder's session only (no judge, no asking). The fix rows show what
the fix session added on top of the Haiku build.

What was missed:

- `ceiling_haiku` missed S2 in all three builds and nothing else. With `AUTH=header` set, a login
  link was still sent; the record says link requests are refused. No Sonnet `ceiling` build missed it.
- `names_haiku` missed the same decisions the Sonnet builds from the same record missed (S2 and S4
  in every build, then C2, C3, C13, E6, S3 by record). Repeat by repeat against the Sonnet build
  from the same record: 35 against 34, 37 against 36, 34 against 34.
- The fix session gained no decision and lost none in all six pairs. It changed 0 to 21 lines; two
  of the six changed nothing. It did not find the S2 miss in any of the three `ceiling` builds.

## Predictions against results

1. `ceiling_haiku` 35 to 38, misses mostly C and E: **missed.** 39 every time; the one miss is S2.
2. `names_haiku` 30 to 33: **missed.** 35.3, level with Sonnet.
3. `ceiling_haiku_fix` recovers at least half the gap: **missed.** It recovered none of the 1 point.
4. `names_haiku_fix` adds 0 to 2: **held** (0).
5. Haiku build under $0.55 and under 300 seconds: **missed both.** It cost $0.67 to $0.74 (about a
   fifth to a third less than Sonnet) and took more than twice as long.
6. Haiku plus the fix costs more than Sonnet alone: **held** ($1.12 against $0.90; $1.34 against $0.96).
7. Judge at least 1 point lower: **missed narrowly.** 14.0 against 14.7.

## Reading

- From a written record, Haiku built as close to what the client wanted as Sonnet did: 1 point
  lower from the full record (inside the noise, but the same decision three times, so probably a
  real blind spot), and level from the asked-for record.
- What limits the result is the record, not the builder. Both models missed the decisions the
  `names` record did not hold.
- Haiku was cheaper per build by about a quarter, not by half, and slower: it took many more turns
  (34 to 94 against 6 to 11) and wrote about a third more code.
- One Sonnet read-and-fix session with no checks to run found nothing that changed a score. It
  made Haiku plus fix dearer than Sonnet alone.
- The hypothesis (Haiku loses 3 or more, mostly C-type; the fix recovers most) is not supported.

Limits as stated above: three repeats, one product, Sonnet baselines from an earlier day, and a
product small enough for one session. This says nothing about Haiku on a large existing codebase.
