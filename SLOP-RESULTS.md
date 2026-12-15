# Slop, part A: results

Run on 2026-12-15 on builds the bench already had. The plan, the four kinds and the predictions are
in `SLOP-PLAN.md`, written first. The script is `harness/ch2/slop.py`; raw results are in `runs/slop/`.

**In one line:** planning did not make the builds bloated by any measure taken without a model.
The blind reader flagged far more in planned builds, but most of what it flagged is features the
client asked for in answers the reader was not allowed to see. The owner's rating decides that part.

## What was measured

| Measure | Builds | How |
|---|---|---|
| 1. Size for the result | all 100 (85 first product, 15 second) | code lines outside tests, per decision matched |
| 2. Code no check needs | 28 (the comparison arms, first product) | each function removed in turn, hidden checks re-run |
| 3. Copies | all 100 | blocks of 6+ near-identical lines appearing more than once |
| 4. Blind reader | the same 28 | one Opus reader per build, four kinds, file and line |
| 5. Owner's rating | 30 of the reader's 408 cases | waiting for the owner |

Before measure 2, the hidden checks were run on untouched copies of three builds. All three gave
the stored score (17, 42 and 45 passed).

## Results: comparison arms (first product, means per build)

| Arm | Builds | Code lines | Matched of 40 | Lines per matched | Copied blocks | Functions | Not needed | Share of functions | Share of lines | Reader cases | Cases per 1,000 lines |
|---|---|---|---|---|---|---|---|---|---|---|---|
| floor | 3 | 687 | 10.7 | 64.5 | 0.0 | 79 | 12.3 | 15% | 10% | 1.7 | 2.4 |
| one | 3 | 817 | 21.7 | 37.7 | 0.0 | 100 | 8.0 | 8% | 8% | 10.3 | 12.6 |
| panel | 3 | 1152 | 27.7 | 41.7 | 0.0 | 116 | 9.7 | 8% | 7% | 18.7 | 16.1 |
| panelnames | 3 | 1191 | 34.7 | 34.4 | 0.0 | 131 | 14.7 | 11% | 7% | 17.3 | 14.6 |
| ceiling | 4 | 1161 | 38.8 | 30.0 | 0.5 | 125 | 3.2 | 3% | 1% | 17.5 | 15.1 |
| ceiling_haiku | 3 | 1241 | 39.0 | 31.8 | 0.0 | 121 | 4.0 | 3% | 2% | 18.0 | 14.5 |
| ceiling_haiku_fix | 3 | 1243 | 39.0 | 31.9 | 0.0 | 121 | 4.0 | 3% | 2% | 15.7 | 12.6 |
| names_haiku | 3 | 1455 | 35.3 | 41.2 | 1.3 | 140 | 11.7 | 8% | 7% | 11.7 | 8.2 |
| names_haiku_fix | 3 | 1456 | 35.3 | 41.3 | 1.3 | 140 | 11.7 | 8% | 7% | 19.3 | 13.3 |

"Not needed" means every hidden check that passed still passed with the function removed. Of 3,346
functions, 7 were reached by a passing check and survived removal; the rest of the not-needed ones
were never reached by a passing check.

Reader cases by kind, all builds of the arm:

| Arm | copy instead of reuse | left behind | not asked for | second way |
|---|---|---|---|---|
| floor | 1 | 0 | 4 | 0 |
| one | 3 | 0 | 27 | 1 |
| panel | 9 | 0 | 41 | 6 |
| panelnames | 5 | 1 | 41 | 5 |
| ceiling | 12 | 1 | 50 | 7 |
| ceiling_haiku | 12 | 5 | 32 | 5 |
| ceiling_haiku_fix | 11 | 3 | 28 | 5 |
| names_haiku | 8 | 0 | 24 | 3 |
| names_haiku_fix | 14 | 1 | 41 | 2 |
| all | 75 | 11 | 288 | 34 |

Measures 1 and 3 for every arm of both products: run `python3 harness/ch2/slop.py report`.
Across all 100 builds copies are rare: 76 builds have none, and no arm averages more than 1.7
copied blocks per build.

## Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | `panelnames` and `ceiling` at least 25% longer than `floor`; lines per matched decision go down | **Held.** +73% and +69% longer; 64.5 lines per matched decision falls to 34.4 and 30.0. |
| 2 | Dead weight 10% to 25% of functions in every arm, arms within 5 points | **Missed.** 3% to 15%; spread 12 points. Builds from the full record carry the least (3%), `floor` the most (15%). |
| 3 | Haiku has more copies and more reader cases per 1,000 lines than Sonnet from the same record | **Missed.** Full record: copies 0.0 against 0.5 blocks, cases 14.5 against 15.1. Panel record with names: copies 1.3 against 0.0, cases 8.2 against 14.6. Haiku builds are longer (+7%, +22%), not sloppier by these measures. |
| 4 | A fix pass adds lines and does not reduce reader cases | **Not a fair test.** The fix passes changed 0 to 5 lines per build. Reader cases moved by -2, -2, -3, +13, +6, +4 on code that is almost the same, which measures the reader's own noise (see limits). |
| 5 | "Not asked for" is the most common kind; "left behind" is rare | **Held.** 288 of 408 cases (71%) are "not asked for"; 11 (3%) are "left behind". |
| 6 | The owner marks under half the sampled cases as slop | Waiting for the owner's rating. |

## What this says, and how far to trust it

- **Planned builds are bigger because they do more.** Lines per matched decision roughly halve
  from `floor` to `ceiling`. More knowledge bought more product per line, not more padding.
- **Almost every function is needed by some check once the build matches the client.** The full
  record leaves 3% of functions that no check needs. `floor` leaves 15%, but that number is unfair
  to `floor`: it passes about 17 checks of 46, and a function that serves a failed decision counts
  as not needed.
- **Copies are too rare here to compare arms.** Small builds made from nothing give little chance to
  copy. Part B (changes to existing code) is the place to look.
- **The reader's count rises with planning (2 cases in `floor`, 17 to 19 in planned arms), but do
  not read that as more slop yet.** The reader saw only the short request and the contract. A
  planned build holds features the client asked for in answers the reader could not see, and
  those are flagged as "not asked for". The owner's rating is the check on this.

## Limits

- Three or four builds per arm. Differences of a few points or a few cases are noise.
- The reader repeats poorly. Six pairs of builds differ by at most five lines (before and after a
  fix pass); their case counts differ by 5 on average and by 13 in one pair. A difference between
  arms smaller than about 5 cases per build means nothing.
- The reader could not see the client's answers or decision record, to keep it blind to the arm.
  That inflates "not asked for" in every arm that had answers.
- Dead weight is a ceiling: a function can matter and have no check. It also counts whole
  functions only, not unused branches or settings inside one.
- Measures 2 and 4 cover the first product only. Templates and tests are in no measure.
- All builds were made from nothing, so "left behind" and "reuse what was there" barely apply.

## Deviations

These were decided while building the script, before the step they affect was run, and are
written here after the fact.

1. **Measure 2, a short cut with the same verdict.** Running every check for every removed function
   would have taken about a day on a busy machine. Instead a first pass records which functions each
   check reaches. A function no passing check reaches is counted as not needed without a second run.
   For the rest, only the checks that reach the function are re-run, shortest first, stopping at the
   first failure. A failure where the removed function was never entered is run once more (none
   stayed unexplained).
2. **Measures 2 and 4 on the comparison arms only** (28 builds), for time and money. Measures 1
   and 3 cover all 100 builds.
3. **Code lines leave out docstrings** as well as blank and comment lines, so they are lower than
   the `code_lines` stored with each build, which counts every line of every Python file.
4. **Functions defined inside another function are removed with their parent**, not on their own.
5. **One baseline differed from the stored score** in one build (one check passed that had failed
   when stored). The other 27 matched exactly.

## Cost

Reader: $10.36 for 28 calls (cap $15). Everything else ran without a model.
