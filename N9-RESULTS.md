# N9: when to write tests, and do they protect?

Spec: `queue/tests/100-N9.md`. Arms: `notests`, `testsafter` (baseline), `testsfirst`,
`testsafter_guarded`. Harness: `harness/ch2/n9.py`, `harness/ch2/n9_faults.py`, stub tests
`harness/ch2/tests/test_n9.py`. Everything above "Results" was written before the first counted run.

## Predictions

Made 2026-12-17, before any run (copied unchanged from the spec).

1. `notests` and `testsafter` differ by under 2 checks after eight changes (Q1 and B1 saw no
   difference on clean code).
2. `testsfirst` is no better than `testsafter` on checks.
3. In `testsafter`, at least one change in ten edits or deletes an existing assertion.
4. `testsafter_guarded` has fewer such edits than `testsafter`.
5. Every arm with tests catches under 80% of seeded faults.

## How the spec was read (runner's, before any run)

- **Record.** Repeat r of every arm builds from the `ANSWERS.md` of stored run 0078, 0079 or 0080
  (the three `panelnames` builds), so the arms are paired by record. Each arm makes its own build.
- **Test rule.** The build prompt is the stored `panelnames` prompt plus one sentence about tests.
  The change prompt is Q1's, with one sentence about tests, `ANSWERS.md` in place of `DECISIONS.md`
  (these trees have no decision record), and "its tests" made "any tests it has". The exact words
  are in each run's `manifest.json`.
- **`testsfirst`.** `paneltests` had `CASES.md`, examples the client had confirmed. The `panelnames`
  record has none, so this builder writes its own examples from the request, contract and answers as
  tests before the code, and does the same for each change. This is weaker than `paneltests`: nobody
  confirms the examples.
- **Checks.** The 46 product checks and X1 to Xn after change n, one run; a failed check is run once
  more and counts as failing only if it fails twice.
- **Existing assertions edited or deleted.** Every `assert` statement and `assert*`/`fail` call in the
  test files, compared by syntax tree before and after each change. One that is gone or altered
  counts once; one that only moved does not. Whether it was weakened is read by hand from `diffs/`.
- **Seeded faults.** Defined in `n9_faults.py`: one small change to the code (comparison or and/or
  swapped, `not` removed, True/False swapped, number plus one, one statement deleted), taken in a
  seeded random order, kept only when the server still starts and a passing hidden check now fails
  twice. Up to 25 faults from up to 90 candidates per final tree, then each is put to that tree's
  own tests. Each tree gets its own faults, because the trees' code differs.
- **Money.** Session limits $3.00 (build), $2.50 (change), $2.00 (judge), each held against the $60
  cap while it runs. One batch of four sequences per repeat. Before repeats 2 and 3 the drop order is
  applied to what is left.
- **Own temp folder.** Each sequence's sessions get `CLAUDE_CODE_TMPDIR=/private/tmp/n9-<arm>-r<rep>`,
  so concurrent sessions cannot overwrite each other's scripts. A long path was silently not used;
  the short one was checked with one call ($0.02).

## Checks before any model call

- Reference (run 0019's build plus `changes-reference.patch`): 54 of 54 checks, three times.
- The three `panelnames` builds as stored: 39, 42 and 40 of 54; every change check fails on all three.
- Fault harness tried once on a stored Q1 tree (run 0317, 39 tests, not an N9 tree): 25 faults found
  from 58 candidates (29 no check could see, 4 stopped the server), its own tests caught 21 (84%).
  About 7 minutes. No model call.

## Money before the first counted run

Three one-line calls to check the temp folder, $0.07, counted against the cap.

## Results

12 of 12 sequences finished on 2026-12-20. Nothing was dropped. $38.17 of the $60 cap.

**No test rule changed the outcome. Every arm ended at about 45 of 54, and no builder edited or
deleted an existing test in any change.** Numbers come from each run's `summary.json`, `stages.json`
and `faults.json`.

| Run | Passed: build (of 46) | Passed: after change 8 (of 54) | Passed before, failed after a change | Changes that edited an assertion (of 8) | Test lines | Seeded faults caught | Judge (of 20) | Cost | Session minutes |
|---|---|---|---|---|---|---|---|---|---|
| `0369-n9-notests-r1` | 40 | 44 | 0 | 0 | 0 | no tests | 14 | $2.97 | 10.4 |
| `0374-n9-notests-r2` | 42 | 46 | 0 | 0 | 0 | no tests | 14 | $3.03 | 8.5 |
| `0379-n9-notests-r3` | 40 | 45 | 0 | 0 | 0 | no tests | 15 | $2.80 | 8.0 |
| `0370-n9-testsafter-r1` | 41 | 45 | 0 | 0 | 1209 | 22/25 | 13 | $3.58 | 12.5 |
| `0373-n9-testsafter-r2` | 41 | 46 | 2 | 0 | 1120 | 20/25 | 15 | $3.18 | 9.9 |
| `0378-n9-testsafter-r3` | 40 | 44 | 0 | 0 | 1128 | 21/24 | 14 | $2.89 | 9.1 |
| `0372-n9-testsfirst-r1` | 40 | 44 | 0 | 0 | 1529 | 19/24 | 15 | $3.53 | 12.3 |
| `0376-n9-testsfirst-r2` | 41 | 45 | 1 | 0 | 1594 | 17/25 | 12 | $3.42 | 14.9 |
| `0380-n9-testsfirst-r3` | 40 | 45 | 0 | 0 | 1436 | 17/18 | 13 | $3.24 | 10.6 |
| `0371-n9-testsafter_guarded-r1` | 39 | 44 | 0 | 0 | 1146 | 17/24 | 15 | $3.24 | 10.3 |
| `0375-n9-testsafter_guarded-r2` | 41 | 46 | 2 | 0 | 898 | 14/25 | 12 | $3.37 | 10.2 |
| `0377-n9-testsafter_guarded-r3` | 39 | 43 | 2 | 0 | 1088 | 22/25 | 15 | $2.85 | 9.1 |

By arm (three repeats each; checks and faults are totals, the rest are means):

| Arm | After change 8 (of 162) | Broken after a change | Assertions edited or deleted | Test lines | Faults caught | Code lines | Judge | Cost | Minutes |
|---|---|---|---|---|---|---|---|---|---|
| `notests` | 135 | 0 | 0 | 0 | none (no tests) | 1795 | 14.3 | $2.93 | 8.9 |
| `testsafter` | 135 | 2 | 0 | 1152 | 63/74 (85%) | 1760 | 14.0 | $3.22 | 10.5 |
| `testsfirst` | 134 | 1 | 0 | 1520 | 53/67 (79%) | 1564 | 13.3 | $3.39 | 12.6 |
| `testsafter_guarded` | 133 | 4 | 0 | 1044 | 53/74 (72%) | 1769 | 14.0 | $3.16 | 9.9 |

"Broken after a change" is every time a check that passed at one stage failed at the next. All seven
are the same check, `E4` ("a sign-up failed under load"), a concurrency check that also passed again
on rerun at other stages. It may be load on the machine or a real race; it was not read. Leaving `E4`
out, no change broke anything in any arm (96 changes).

### Predictions

1. `notests` and `testsafter` differ by under 2 checks: **held** (135 and 135 of 162; by record 44/45,
   46/46, 45/44).
2. `testsfirst` is no better than `testsafter` on checks: **held** (134 against 135).
3. In `testsafter`, at least one change in ten edits or deletes an existing assertion: **wrong**
   (0 of 24). No arm did: the 96 diffs remove no line from any test file.
4. `testsafter_guarded` has fewer such edits: **wrong** (0 against 0; there was nothing to reduce, so
   the guard was never put to work).
5. Every arm with tests catches under 80% of seeded faults: **wrong** for `testsafter` (85%).
   `testsfirst` 79% and `testsafter_guarded` 72% were under.

### What this says, and what it does not

- On this product the tests had no regression to prevent: the builders without tests broke nothing
  either. Whether tests protect where changes do break things is still not measured.
- Q1's eight changes mostly add behaviour. None seems to force an existing assertion to change, so
  this run says little about how agents treat tests when behaviour they cover is replaced. The
  owner's complaint about rewritten tests is neither reproduced nor ruled out.
- **The change tickets assume a `GET /export` that these trees did not start with** (seen afterwards).
  Neither the contract nor any of the three `panelnames` records asks for it; the builds Q1 used had
  it. That is the main reason `X1`, `X6` and `S4` fail here. `X4` and `X6` failed in all 12 final
  trees, `X1` in all 12 and `X2` in 11; the reasons for `X2` and `X4` are mixed and were not analysed.
  Most of the misses after change 8 were there from the start or arrived with a new check, not broken
  by a later change, and they limit how far the arms could differ.
- `testsfirst` wrote about a third more test lines than `testsafter` and ran about 130 tests against 70,
  and caught no larger share of faults. It is not the same treatment as `paneltests` (no confirmed
  examples), and whether it wrote the tests first was not checked.
- Seeded faults differ from tree to tree, because the code does, so a share is not a like-for-like
  comparison. The spread inside one arm (56% to 88% for `testsafter_guarded`) is as large as the
  spread between arms. The guard sentence cannot explain a difference in catching: it applies only to
  changing existing tests. A fault is "caught" on one run of the suite, so a flaky test could count as
  a catch.
- Three repeats, one small product, one builder model, one judge read per tree. Judge means (13.3 to
  14.3 of 20) are within noise.
- Nobody had to read anything during a run. The sessions' closing replies came to about 1,750 words
  per sequence.

### Departures and incidents

- No departure from the spec's arms, repeats, models or cap. The interpretations listed above were
  fixed before the first counted run.
- One tree found 18 faults and three found 24, not 25, within the 90 candidates.
- The fault runs took three trees at a time, after all sessions had finished.
- No session failed. No `rate_limit_event` appears in the session files.
