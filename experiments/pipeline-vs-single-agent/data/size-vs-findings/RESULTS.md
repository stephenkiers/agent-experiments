> **Published copy.** Repository names are aliased (private repo B, C, D...), and change keys, PR
> numbers and flow ids in `data.csv` are replaced by salted hashes (the salt was not kept). The
> builder script `build_data.py` and `prs.json` are not included, because they read private review
> history. `analysis.py` and `tables.md` are included and `python3 analysis.py` re-creates
> `tables.md` from the published `data.csv`.

# R6 step 1 (retrospective): does size let more mistakes through?

Written 2026-12-15. Built from stored review and flow history on this machine.
Files here: `build_data.py` (builds `data.csv`, `coverage.txt`), `analysis.py` (prints `tables.md`), `prs.json` (read-only `gh pr list` for claude-helpers).
All numbers below are in `tables.md`. Re-run: `python3 build_data.py && python3 analysis.py > tables.md`.

## Plain summary

**What the data says**

1. Bigger changes get more serious findings per change. The top quarter by diff lines gets about 6 times the serious (critical + high) findings of the bottom quarter (2.39 vs 0.36, n=719). This holds before October and from October on.
2. Serious findings per 100 changed lines fall as changes get bigger. They never rise. Bottom quarter 0.40 per 100 lines, top quarter 0.06. There is no size at which density starts to climb.
3. Diff lines is the best single predictor of serious findings (Spearman +0.35 overall, +0.49 before October, +0.43 from October). Files touched is weaker (+0.27, +0.42, +0.29). Planned units and plan decisions are no better than diff lines where we have them.
4. Fix rounds barely move with size in the classic flow (0.73 in the smallest quarter, 0.82 in the largest, n=175). Hard stops rise modestly (1.4 to 2.3). In flow3, check failures and hard stops are about 3.5 times higher in the largest quarter than the smallest, but n is 14 per quarter.
5. The only measure of mistakes that escaped review (later fix PRs that cite the change) shows no link to size. It is too sparse to trust: 14 of 224 merged PRs have one.

**What the data cannot say**

- It cannot say whether bigger changes let more mistakes *through*. Almost every outcome here is a mistake the review *caught*. Falling density with size fits two opposite stories: big changes are cleaner per line, or review catches a smaller share in a big diff. The data cannot separate them.
- One hint points to the second story. Total findings per change stop growing above about 3,200 lines (31 per change at 3,201-6,400 lines, 32 above that), while lines keep growing. That looks like a reviewer ceiling, not cleaner code. This is an inference, not a measurement.
- It cannot say anything about owner minutes. They are not recorded anywhere.

## Samples and row counts

| sample | what a row is | n |
|---|---|---|
| all rows in `data.csv` | one review run or one flow3 ticket | 861 (806 review, 55 flow3) |
| REVIEW | first classic `/expert-review` of a change, diff size known | 719 (397 before October, 322 from October) |
| FLOW1 | REVIEW rows joined to an expert-flow v1 record | 175 (all from 2026-10-13 on) |
| FLOW3 | flow3 tickets that reached review, size known | 54 (40 claude-helpers, 14 private repo B; Nov-Dec) |
| post-merge | claude-helpers merged PRs matched to a reviewed change | 224 |

Repos in REVIEW: private repo B 382, claude-helpers 203, private repo C 56, private repo D 18, private repo E 17, private repo G 15, others 28.
Re-reviews of the same change (81 rows) are kept in `data.csv` but left out of the tables.
"Before October" means before 2026-10-01.

## Headline tables

### Quartiles by diff lines, REVIEW sample, all periods (n=719)

| quartile | n | diff lines | serious per change | share with >=1 serious | medium per change | low per change | serious per 100 lines | all findings per 100 lines | re-reviews per change |
|---|---|---|---|---|---|---|---|---|---|
| Q1 | 180 | 1-245 | 0.36 | 0.24 | 1.71 | 3.05 | 0.395 | 5.60 | 0.09 |
| Q2 | 180 | 246-793 | 1.11 | 0.49 | 3.86 | 7.43 | 0.225 | 2.51 | 0.13 |
| Q3 | 179 | 796-1765 | 1.79 | 0.56 | 5.66 | 11.06 | 0.146 | 1.51 | 0.08 |
| Q4 | 180 | 1781-43623 | 2.39 | 0.66 | 8.43 | 16.07 | 0.056 | 0.63 | 0.14 |

### Same, split by period

| period | quartile | n | diff lines | serious per change | share with >=1 serious | serious per 100 lines |
|---|---|---|---|---|---|---|
| before October | Q1 | 101 | 1-203 | 0.50 | 0.32 | 0.651 |
| before October | Q2 | 98 | 206-598 | 1.34 | 0.69 | 0.347 |
| before October | Q3 | 99 | 603-1425 | 2.45 | 0.73 | 0.253 |
| before October | Q4 | 99 | 1438-10097 | 3.55 | 0.81 | 0.120 |
| October on | Q1 | 81 | 1-345 | 0.15 | 0.11 | 0.120 |
| October on | Q2 | 81 | 377-1144 | 0.47 | 0.19 | 0.064 |
| October on | Q3 | 79 | 1163-2135 | 0.76 | 0.37 | 0.048 |
| October on | Q4 | 81 | 2138-43623 | 1.60 | 0.59 | 0.028 |

The time confound is real. Serious findings per change fell from 1.95 to 0.75 while the median change grew from 598 to 1,144 lines. Pooling the periods understates the size effect (Spearman +0.35 pooled, +0.49 and +0.43 within each period). Read the split tables, not the pooled one.

### Where does density change? Fixed bands, serious per 100 lines

| diff lines | n all | all | n before Oct | before Oct | n Oct on | Oct on |
|---|---|---|---|---|---|---|
| 1-50 | 61 | 1.034 | 38 | 1.601 | 23 | 0.185 |
| 51-100 | 49 | 0.371 | 31 | 0.583 | 18 | 0.000 |
| 101-200 | 50 | 0.322 | 30 | 0.479 | 20 | 0.072 |
| 201-400 | 80 | 0.317 | 58 | 0.368 | 22 | 0.176 |
| 401-800 | 122 | 0.203 | 74 | 0.319 | 48 | 0.025 |
| 801-1600 | 163 | 0.151 | 80 | 0.236 | 83 | 0.075 |
| 1601-3200 | 119 | 0.094 | 55 | 0.162 | 64 | 0.035 |
| 3201-6400 | 56 | 0.066 | 27 | 0.075 | 29 | 0.058 |
| 6401 and up | 19 | 0.015 | 4 | 0.054 | 15 | 0.010 |

Before October density falls at every step. From October on it is low and bumpy (0.01 to 0.18) with no upward trend. The October-on bands under 400 lines have about 20 changes each and almost no serious findings, so their rates are noisy.

Serious findings per change do have a step. From October on, changes of 3,201-6,400 lines average 2.34 serious findings and 76% have at least one, against 0.80 and 44% for 1,601-3,200 lines (n=29 and 64). Before October the climb is steady with no step.

### Spearman rank correlations, REVIEW sample

| size measure | vs serious, all (n) | before Oct (n) | Oct on (n) | vs re-reviews, all |
|---|---|---|---|---|
| diff lines | +0.35 (719) | +0.49 (397) | +0.43 (322) | +0.05 |
| files touched | +0.27 (719) | +0.42 (397) | +0.29 (322) | +0.03 |
| code lines (not test, not doc) | +0.29 (716) | +0.37 (394) | +0.42 (322) | +0.01 |
| test lines | +0.28 (716) | +0.43 (394) | +0.27 (322) | +0.06 |
| doc lines | +0.19 (716) | +0.27 (394) | +0.42 (322) | -0.03 |
| reviewers run (panel size) | +0.44 (703) | +0.52 (386) | +0.32 (317) | +0.08 |
| review effort level | +0.15 (113) | -0.03 (35) | +0.23 (78) | +0.00 |

All size-vs-serious values on 300+ rows have p below 0.001. No size-vs-re-reviews value is distinguishable from zero.
Diff lines vs serious with panel size held fixed (rank partial correlation): +0.12 all, +0.24 before October, +0.30 October on. So about half the raw link survives once panel size is taken out.
By repo the direction is the same everywhere with enough rows: claude-helpers +0.31 (203), private repo B +0.35 (382), private repo C +0.43 (56), private repo E +0.76 (17).

### FLOW1: fix rounds, check failures, hard stops by diff-lines quartile (n=175, all October on)

| quartile | n | diff lines | serious per change | fix rounds | check (verify) failures | hard stops | implement failures | owner answers |
|---|---|---|---|---|---|---|---|---|
| Q1 | 44 | 6-603 | 0.00 | 0.73 | 0.41 | 1.43 | 0.50 | 0.91 |
| Q2 | 44 | 619-1401 | 0.73 | 0.73 | 0.23 | 1.86 | 0.73 | 1.07 |
| Q3 | 43 | 1407-2258 | 0.51 | 0.74 | 0.16 | 1.86 | 0.60 | 1.35 |
| Q4 | 44 | 2294-43623 | 1.95 | 0.82 | 0.41 | 2.34 | 0.82 | 1.66 |

Spearman, FLOW1:

| size measure | n | vs serious | vs fix rounds | vs check failures | vs hard stops | vs implement convergence rounds |
|---|---|---|---|---|---|---|
| diff lines | 175 | +0.46 | +0.06 | +0.07 | +0.24 | +0.27 (n=92) |
| files touched | 175 | +0.30 | +0.03 | +0.05 | +0.27 | +0.19 (n=92) |
| planned units | 131 | +0.40 | +0.18 | -0.15 | +0.19 | +0.39 (n=92) |
| plan steps | 72 | +0.23 | +0.24 | -0.21 | -0.07 | +0.03 (n=40) |
| plan decisions | 135 | +0.33 | +0.04 | -0.12 | +0.20 | +0.06 (n=76) |
| plan questions | 135 | +0.34 | +0.16 | -0.07 | +0.21 | -0.03 (n=76) |

Planned units is the only measure with a link to fix rounds that clears p 0.05, and it is weak (+0.18). Units also track implement convergence rounds best (+0.39).

### FLOW3 by diff-lines quartile (n=54, Nov-Dec)

| quartile | n | diff lines | serious (round 0) | serious per 100 lines | review rounds | check failures | hard stops |
|---|---|---|---|---|---|---|---|
| Q1 | 14 | 59-485 | 0.07 | 0.031 | 2.71 | 3.36 | 1.14 |
| Q2 | 13 | 492-846 | 2.54 | 0.388 | 3.38 | 11.08 | 3.85 |
| Q3 | 13 | 847-1549 | 4.69 | 0.378 | 3.54 | 12.31 | 3.54 |
| Q4 | 14 | 1835-9157 | 6.71 | 0.168 | 2.93 | 11.79 | 3.93 |

Spearman, FLOW3 (n=54 unless noted): diff lines vs serious +0.49, vs check failures +0.50, vs hard stops +0.51, vs review rounds +0.15. Acceptance criteria in the plan: +0.50, +0.53, +0.45, +0.32. Planned units: +0.41, +0.41, +0.36, +0.08. Files (n=40): +0.32, +0.51, +0.46, +0.17.
flow3 is the one place where density is not highest for the smallest changes. Changes under about 490 lines came out nearly clean (1 of 14 had a serious finding). Above that the rate jumps and then falls again in the top quarter. The step is at roughly 500 lines, on 14 tickets, in one month. Treat it as a lead, not a result.

### Post-merge fix proxy, claude-helpers (n=224 merged PRs)

| quartile by final PR lines | n | range | later fix PRs per change | share with >=1 |
|---|---|---|---|---|
| Q1 | 56 | 4-591 | 0.04 | 0.04 |
| Q2 | 56 | 599-1307 | 0.07 | 0.07 |
| Q3 | 56 | 1315-2335 | 0.07 | 0.07 |
| Q4 | 56 | 2352-11387 | 0.07 | 0.07 |

Spearman PR lines vs later fix PRs: +0.06 (p about 0.41). No signal. Only 14 PRs have a later fix PR at all.

## Measured vs inferred

**Measured** (counted from stored files)
- Diff lines, lines added and deleted, files: counted from each review's `full-diff.patch`. Checked against the review's own `diff-index.md` stat: 795 compared, 5 differ by more than 5%.
- Code, test, doc line split: by file path pattern (inferred classification, measured counts).
- Critical, high, medium, low findings: from `findings.json` (418 rows), else the report's "Total Findings" line (375), else headings (13), or flow3 `state.json` (55). The first two sources agree on serious counts in 405 of 406 reviews that have both.
- Reviewers run: count of reviewer pass files in the review directory.
- Fix rounds, verify failures, hard stops: lines in each flow's `log.md` and counts in `state.json`.
- Planned units, plan decisions and questions: `units.json` and `questions/plan-*.json` (v1); `state.json` (flow3).
- PR size: `gh pr list` for claude-helpers.

**Inferred**
- Which review belongs to which flow: 143 by the flow's recorded review directory, 32 by repo plus issue number. The 32 could be wrong.
- "First review of a change": same repo and same normalised branch name.
- Post-merge fixes: a later merged PR whose title looks like a fix or follow-up and that cites the PR or issue number. Misses unlabelled fixes and counts planned follow-ups.
- flow3 size for claude-helpers: recomputed as `git diff main...<reviewed commit>`. flow3's own number included merged-in main for 14 of 39 tickets (one showed 87,982 lines against a real 567).
- "Review hits a ceiling on big diffs": a reading of the flat findings-per-change above 3,200 lines. Not tested.

## Limits

1. **Findings are caught mistakes, not escaped ones.** The question asked about mistakes getting through. The only escape measure is the weak post-merge proxy.
2. **Panel size is tied to size.** Bigger diffs get more reviewers, and more reviewers find more. Panel size alone correlates +0.44 with serious findings. Holding it fixed cuts the size link roughly in half.
3. **Time confound.** Process changed in October. Flow records exist only from 2026-10-13, flow3 only from late November. So nothing about fix rounds or check failures can be compared across periods.
4. **Effort level is recorded for 120 rows only.** Plan effort is recorded for none. Reviewers run stands in for it.
5. **Per-100-lines rates punish big diffs mechanically.** Many large diffs are mostly tests, docs or generated text. The code-lines split shows the same falling pattern, but the split is by file name only.
6. **Small flow3 sample.** 54 tickets, 14 per quartile. 21 flow3 tickets never reached review and are left out; if big tickets stall before review more often, that biases the sample.
7. **private repo B flow3 sizes (14 rows) could not be recomputed** (no git access to that repo in scope). They may include merged-in main. The claude-helpers-only correlations are reported next to the pooled ones for this reason and agree in direction.
8. **Owner answers for flow3 came out as zero on every row.** That is a parsing gap, not a finding. Owner answers are usable only for FLOW1.
9. **Fix rounds are nearly a constant in v1.** Most flows run the fix step once by design, so it has little room to vary with size.
10. **Check failures mean different things in the two flows.** v1 counts failed verify steps. flow3 counts every non-passing check event, including retries inside a stage. Do not compare the two levels.
11. **Left out on purpose:** the two `flow3-archive` private repo B entries (repeat runs of one ticket), review directories for repos outside scope, `is-it-done` audit directories, and PR-mode reviews of coworker PRs are not separated (10 rows).
12. **Units of analysis are not independent.** Stacked branches and tickets in one epic share code and reviewers. The p values are rough guides only.

## Predictions

Read after the results were computed.

| # | prediction | outcome | evidence |
|---|---|---|---|
| 1 | Serious findings per 100 lines are flat for small and medium changes and rise for the largest quarter | **Missed** | Density falls at every quartile in both periods (0.395, 0.225, 0.146, 0.056 pooled). The largest quarter is lowest. flow3 shows a rise from the smallest quarter to the second, then a fall at the top (n=54). |
| 2 | Files touched or planned units predict serious findings better than diff lines | **Missed** | Diff lines beat files in every sample: +0.35 vs +0.27 (n=719), +0.46 vs +0.30 (FLOW1), +0.49 vs +0.32 (flow3). Planned units: +0.40 vs +0.46 for diff lines on the 131 FLOW1 rows with units; +0.41 vs +0.49 in flow3. Only plan acceptance criteria in flow3 tie diff lines (+0.50 vs +0.49, n=54), which is inside the noise. |
| 3 | Largest quarter has more than twice the fix rounds of the smallest; fix rounds and check failures rise faster than linearly | **Missed for fix rounds; mixed for check failures** | Fix rounds: 0.82 vs 0.73 in FLOW1 (1.1x), review rounds 2.93 vs 2.71 in flow3, re-reviews 0.14 vs 0.09. Check failures: 0.41 vs 0.41 in FLOW1; 11.8 vs 3.4 in flow3 (3.5x, n=14 each), with hard stops 3.9 vs 1.1. The flow3 jump is more than twice, but the median change is 14x bigger, so it is not faster than linear. |
| 4 | History too thin on owner minutes and post-merge fixes to say anything | **Held** | Owner minutes are not recorded. Post-merge fixes exist only as a weak proxy with 14 hits in 224 PRs and no size signal. Owner answers (a count, not minutes) exist for FLOW1 and rise mildly with size (0.91 to 1.66 per flow, rho +0.13, p about 0.10). |
| 5 | Fewer than 150 reviewed changes will have both a size measure and an outcome | **Missed** | 719 first reviews have diff size and finding counts. 175 also have flow outcomes. 54 flow3 tickets have both. |
