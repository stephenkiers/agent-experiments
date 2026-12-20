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
