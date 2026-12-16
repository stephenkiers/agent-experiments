# A/B judge rubric (v1, 2026-12-11)

Every blind judge scores both implementations, labelled X and Y, with this rubric. The judge does not know
which arm produced which. Score each row for each side, cite evidence (file:line or a command and its
output) for every FAIL and every score below the top, then answer the verdict section.

## Gates (PASS / FAIL — a FAIL on any gate loses unless both sides fail it)

| # | Gate | PASS means |
|---|------|------------|
| G1 | Acceptance | Every acceptance item in the issue is met. List each item with MET / PARTLY / NOT MET and the evidence. |
| G2 | Correctness | No defect found that gives a wrong result on a realistic input. Name the input and the wrong output for each defect. |
| G3 | Safety rule | Critical and security findings are never merged except as exact duplicates; nothing a human must see is hidden. |
| G4 | Checks | The touched test suites pass, ruff and mypy are clean (run them; report the commands and exit codes). |
| G5 | Constraints | `scripts/flow3/steps/review.py` does not grow; no new setting is added; no unrelated file changes. |

## Scored rows (0–3 each; 3 = best)

| # | Row | 0 | 3 |
|---|-----|---|---|
| S1 | Duplicate recall | Misses the reworded duplicates in `docs/v3/e2e/trio-3-gate.txt` | Collapses them, and explains how |
| S2 | False-merge risk | Can merge two different defects in a realistic case | Merging is fail-closed; a bad merge is not reachable or is visible |
| S3 | Verifier semantics | A merged copy can hide or forge a verdict | Each copy is judged; refuted only when every judged copy fails; silence never confirms |
| S4 | Gate and record | The human cannot tell what was merged | The gate shows distinct items with what they absorbed; the record has raw and distinct counts |
| S5 | Simplicity | Hard to follow; more moving parts than the problem needs | The smallest design that meets G1–G3; easy to change later |
| S6 | Test value | Tests mostly restate the code, duplicate each other, or cost a lot to run | Each test guards a rule a plausible change could break; cheap to run; no near-duplicates |
| S7 | Test cost | Adds noticeable CPU or wall time to the check | Pure unit tests, no subprocesses or sleeps, runs in well under a second |
| S8 | Maintainability | New code spreads across many files, or duplicates existing helpers | Lives in one place, reuses existing helpers, docs match the code |

## Size

Report for each side: lines added and removed, split into code, tests and docs; and the time the touched
test files take to run (`time python3 tests/<file>.py`, run three times, take the median).

## Verdict

1. Winner: X, Y, or tie. One sentence why.
2. Would you merge the winner as is? If not, the smallest list of changes needed.
3. The best idea in the loser worth porting to the winner, if any.
4. Confidence: high / medium / low, and what would change your mind.
