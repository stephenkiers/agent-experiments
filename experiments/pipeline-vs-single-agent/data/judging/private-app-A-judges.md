# Judge reports for private app A, rewritten as aliased summaries

The original reports quote file paths, function names and product terms from a private repository.
They are not copied here. These summaries keep every verdict, score, gate result and the reasons given,
with the product detail replaced by neutral words. The patches are not published.

All three judges were Claude Opus, given the diffs under random letters with no arm names. None ran
code; each read the diff, the issue and the rubric. The letter-to-arm mapping was opened only after
each verdict.

## A-1: a record's matching key depended on the order of its linked parts (medium)

Labels: X = C, Y = F. One judge. Scoring was correctness, completeness and maintainability out of 10.

| | Correctness | Completeness | Maintainability |
|---|---|---|---|
| C | 6 | 5 | 8 |
| F | 8 | 9 | 6 |

- Winner: F.
- F was the only build that kept records stored under the old key readable (the owner had ruled this
  in scope after C launched, so C never saw that ruling) and the only one whose agent-tool client
  carried the conflict reason back.
- Against F: 9 dead spec-test duplicates, and 3 red tests in the full check that its own gate had not
  run.
- The owner kept F and sent it back to flow3 with the judge's list and the 3 red tests.

## A-2, code round: a scheduled item stayed flagged as late after the related record was saved (medium)

Labels: X = C, Y = F. F's side is the code of A-3 and A-5 together (flow3 split the ticket); C's side is
its single build. Documentation was removed from both diffs. Rubric v1, with S1 to S4 skipped because
they are specific to #1053.

| Gate or score | C (X) | F (Y) |
|---|---|---|
| G1 acceptance (5 items) | 2 met, 2 partly, 1 not met | 3 met, 1 partly, 1 not met |
| G2 correctness | 4 defects (below) | 1 open question, later checked and cleared |
| G3 nothing hidden | FAIL (minor): a failed close is logged only to the console while the save reports success; the response does not say which item was closed | PASS: the user and the agent tool are told exactly what was closed |
| G4 checks | not run | not run |
| G5 no unrelated files | PASS (7 files) | PASS with a scope note (45 files, a new required argument on a shared import function) |
| S5 simplicity | 3 | 1 |
| S6 test value | 2 | 1 |
| S7 test cost | 1 | 1 |
| S8 maintainability | 2 | 2 |
| Size, code | +352 / -49 | +933 / -204 |
| Size, tests | +391 / -3 | +2357 / -79 |

C's defects named by the judge:

1. A repeat write re-closes an item the user had reopened, because the close runs on every write and
   not only when a link is new.
2. No kind check: an explicit link to an item of another kind closes it too.
3. A common stop word ("with") in a name can be the only matching word, so the wrong item is picked
   and closed.
4. The close is a separate write after the save, not in the same transaction.

F's caveats named by the judge:

1. Overlapping test and spec-test pairs in three suites; more than 2,300 added test lines across 30
   files.
2. A 20 ms sleep in one server test.
3. The close is a direct database update that bypasses the store's history. The judge could not tell
   whether a cached reader would then show a stale state. A read-only agent checked this afterwards:
   there is no cache and the state is derived at render, so it is not a bug. There is also no
   end-to-end test of the main path.

- Verdict: winner F, confidence medium-high.
- Would merge F as is: not quite. It needs the duplicate test pairs merged and the sleep replaced.
- Best idea in C to port: before saving, the page names the item that will be closed.
- The judge would change its mind if F's suite failed when run, if the direct close left a stale view,
  or if the owner judged F's wider scope out of bounds. In that case C, with its defects fixed, would
  be the better base.
- Caveat written into the log: F had the owner's later rulings and Claude's factual help. C had
  neither.

## A-2, docs round

Labels: P = F (the docs from A-3, A-5 and A-6), Q = C. Rubric: D1 accuracy, D2 coverage, D3 placement,
D4 readability.

- Winner: P (F).
- F amended three of the app's decision records and the glossary, consistently with each other. It
  introduced one false claim while fixing review finding r0-21.
- C amended one decision record and left another record contradicting it.
- C was easier to read and had fewer errors per line (16 added lines against about 38 across four
  files), which the judge said kept it close. C's docs also did not say that its API could close an
  item of another kind, which its code did.
- Neither documented the owner's decision on backfilling old records.
- No confidence level was given for this round.
- F's docs ticket (A-6) received 3 owner answers that C's docs never got.
