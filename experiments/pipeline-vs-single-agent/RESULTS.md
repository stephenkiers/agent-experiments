# Results

All costs are US dollars at list price. "Active" minutes exclude time F spent parked on a card,
waiting for the owner. That waiting time is shown separately as "person wait" and, at the owner's
direction, is left out of every time comparison. Sources for every number are in `data/`.

## Summary of all judged pairs

| Ticket | Size | Winner | Judge verdicts | Cost C | Cost H | Cost F | Active min C | Active min H | Active min F | F person wait (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| #1053 | small | C | C, C | $3.23 | not run | $31.15 | 8 (build only) | not run | not split out (wall 98) | about 25 |
| #955 | small | C | C, C | $0.75 | $2.91 | $2.80 | 4 | 32 | 24.6 | 0.4 |
| #921 | small | C | C, C | $0.86 | $3.22 | $7.21 | 7 | 46 | 19.7 | 230.2 |
| #919 | medium | F | F, F | $1.29 | $6.16 | $37.20 | 4 | 31 | 97.0 | 85.1 |
| #942 | medium | F | C, F (see below) | $2.40 | $4.49 | $41.75 | 17 | 22 | 62.7 | 616.2 |
| A-1 | medium | F | F (one judge) | $4.86 | not run | $65.47 | about 63 | not run | 107.6 | 433.7 |
| A-2 | medium | F | F code, F docs (one judge each) | $4.58 | not run | $103.63 | about 18 | not run | 183.0 and one child not recorded | 1,163.0 and one child not recorded |

Totals:

| Arm | Round 0 | Round 1 | Round 2 | All |
|---|---|---|---|---|
| C | $3.23 | $5.30 | $9.44 | $17.97 |
| H | not run | $16.78 | not run | $16.78 |
| F | $31.15 | $88.96 | $169.10 | $289.21 |

Judges, orchestrator and plan writing are not included in any arm's cost.

## Round 0: the pilot, claude-helpers #1053 (small)

The ticket asked flow3's review to collapse reworded duplicate findings.

- **C** built from the plan in about 8 minutes: +312/-15 lines over 7 files, minimum check passed, no
  human touches. It could not read the issue (`gh issue view` was denied) and worked from the plan
  alone. It tightened its matching rule by itself after existing tests broke. Cost $3.23, which
  includes a later cowboy fix session.
- **F** reached the merge gate after 1 hour 38 minutes of wall time, for $31.15. Its diff was
  +1,750/-47 over 10 files.
  - It reported "ready to merge" while its own new suite failed 7 of 26 tests and an existing suite
    failed 1.
  - It raised one real plan question (match-source). The owner took about 25 minutes to answer it,
    with two free-text conditions that flow3 dropped; they were re-sent.
  - It also raised 8 beyond-scope cards (7 file it, 1 leave), one judgment review card (r0-44, fix)
    and three test-tightening cards that the orchestrator answered.
  - After the r0-44 fix the spec test was red, because the fixer had not been allowed to edit that
    test. The orchestrator made a 4-line fix by hand and resumed.
- **Judges** (Opus, X = F, Y = C):

| | Judge 1 | Judge 2 |
|---|---|---|
| Winner, confidence | C, high | C, medium |
| F gates | G1 partly, G2 fail, G4 fail (7 new and 1 existing test red), G5 fail (a constrained file grew by one line) | G1, G2, G3 pass; G4 fail; G5 fail |
| C gates | all pass | G1 pass, G2 fail, G3 fail, G4 pass, G5 pass |
| F scores S1-S8 | 1, 3, 2, 3, 0, 1, 1, 1 | 2, 2, 2, 3, 1, 1, 1, 1 |
| C scores S1-S8 | 1, 1, 1, 3, 3, 2, 2, 3 | 1, 0, 1, 2, 3, 2, 2, 2 |

- Judge 2's point against C: its matching ignored line numbers, so it could merge two different
  findings. Both judges named a line window as the fix to port into C. C won and went to PR #1073
  with the ports. F's PR #1068 was left open for the owner.

## Round 1: claude-helpers, three arms

### Per ticket

| Ticket | Lines C | Lines H | Lines F | Judge confidence | Ported into the winner |
|---|---|---|---|---|---|
| #955 (small) | +35/-1, 2 files | +52/-1, 2 files | 145 changed | medium, medium-high | regex-only check with a 9-digit cap, value echoed in the error, overflow case in the test loop |
| #921 (small) | +34/-1, 2 files | +33/-1, 2 files | +278/-6, 5 files | high, high | H's clean-path race test; F's doc wording, shortened |
| #919 (medium) | +278/-9, 5 files | +625/-9, 5 files | +2,519/-49, 11 files | high, high | an expiring-placeholder rule added by a cowboy port; PR #1110 (F plus port) |
| #942 (medium) | +484/-0, 5 files | +788/-2, 5 files | +1,969/-32, 21 files | medium-low (C), medium-high (F) | 4 cowboy port commits ($1.62): fixture fixes, a safer write, rename handling; PR #1116 |

Wall time for F, start to merge gate: 25 minutes on #955, about 250 on #921, 182 on #919 and 679 on
#942. Most of the difference from active time is person wait.

What the judges said:

- **#955.** F was the only arm correct on every probe: it rejected overflow and leading zeros. But it
  added a 134-line test file with duplicated tests for a fix of about 35 lines. H's test locked in
  the overflow bug as expected behaviour. Both judges picked C.
- **#921.** The fix line was identical in all three arms. F added out-of-scope validation and a
  258-line test file that copied helpers. H's test reused a test label and patched a process call
  globally. Both judges picked C.
- **#919.** Only F met the behaviour the owner settled through cards (6 of 7 items). C and H deleted
  unmarked folders after 10 minutes, and a probe showed both deleting a folder under a live child
  process. H also reported failed link removals as removed. F's diff was about 2,500 lines with some
  scope creep and slow tests (118 and 65 seconds). Both judges picked F. This was the first ticket C
  lost, and C's and H's plan predated the owner's answers.
- **#942.** The judges split:
  - Judge 1 picked C, medium-low, on gate G4 alone: three of F's test suites were red. It wrote that
    F wins outright if those turn green with test-only fixes. They did; they were fixture bugs.
  - Judge 2 picked F, medium-high. F was the only side whose figures were right. C and H reported
    8.5 hours active for a driver that had been dead for 8 hours (F reported 0.67), showed untimed
    checks as 0 seconds, and printed +0/-0 rows.
  - F met all 7 owner decisions; C and H met none fully.
  - F was recorded as the winner, under judge 1's own condition.

### Where F's time and money went (round 1)

Stage time excludes parked time. Build means spec tests and implement.

| Ticket | Review rounds | Plan | Build | Review | Fix |
|---|---|---|---|---|---|
| #955 | 1 | 3.3 min, $1.87 | 1.0 min, $0.15 | 19.8 min, $0.74 | 0.2 min, $0.04 |
| #921 | 1 | 8.6 min, $5.33 | 2.5 min, $0.17 | 2.8 min, $1.21 | 5.3 min, $0.50 |
| #919 | 3 | 28.0 min, $14.42 | 9.2 min, $1.08 | 22.0 min, $19.57 | 37.5 min, $2.13 |
| #942 | 3 | 13.9 min, $16.68 | 12.5 min, $2.24 | 22.8 min, $21.16 | 13.1 min, $1.67 |

- Writing the code cost $0.15 to $2.24.
- On the medium tickets, planning ($14 to $17) and three review rounds (about $20) were about 85% of
  F's spend.
- In the review rounds, a Sonnet reader counted "major" findings per round:
  - #919: 6, 5 and 4, mostly fix-break-fix in deletion code.
  - #942: 6, 2 and 0.
  - #955 and #921: none.
- About 60% of triage rows were duplicates.
- Each review round on the medium tickets cost $5.66 to $9.33, over 90% of it review rather than fix
  (`data/round1/ab-rounds.md`).

### Tests (round 1)

| Ticket | Test lines C | Test lines H | Test lines F | Notes |
|---|---|---|---|---|
| #955 | 28 | 45 | 134 | Only F rejects overflow. H's test asserts the overflow bug passes. |
| #921 | 62 | 32 | 259 | H's one race test is nearly line for line C's. Only F tests the defensive paths. |
| #919 | 132 | 401 | 1,571 | H adds edge cases C lacks. F alone kills real processes; slow. |
| #942 | 197 | 225 | 1,131 | C and H miss the same defects. F's tests pin the defects the judge found. 3 of F's 10 suites failed on its own branch (fixture bugs). |

- H and C missed the same defects everywhere.
- F's tests caught real things the others missed, at 5 to 12 times the test volume, with heavy
  overlap between its spec-blind and ordinary test files.

### Cards (round 1)

| Ticket | Owner cards | Orchestrator cards | Needless or repeated |
|---|---|---|---|
| #955 | 0 | 1 (plan confirm) | the plan-confirm card itself |
| #921 | 3 | 1 | one low-impact wording card parked about 3 hours unseen; one mechanical spec-test card |
| #919 | 9 | 1 | a plan-split card; one decision asked on two cards; a round-2 re-ask |
| #942 | 7 or 8 | 5 | a plan-split card; three cards for one decision; a round-2 re-ask; one card about seconds of interpreter time |

`data/cards.md` lists each card. The log and the card file differ by one card on #921 and #942; both
counts are given.

## Round 2: private app A, C against F

### A-1: a record's matching key depended on the order of its linked parts (medium)

| | C | F |
|---|---|---|
| Result | done: 3 commits, 21 files, +960/-37 | merge gate: 45 files, +3,047/-62 |
| Full check | 6,633 pass, 0 fail, 7 skipped | 3 failures in F's own new tests; F's gate had run only the tests check and said ready |
| Cost | $4.86 | $57.0 at the gate, $65.47 at merge (plan $14.88) |
| Time | about 63 minutes | 107.6 active, 433.7 person wait |
| Owner cards | none (cannot ask) | 4: one answered "leave" after a read-only data check found 0 of 37 stored records affected; three answered "fix" |
| Judge (X = C, Y = F), out of 10 | correctness 6, completeness 5, maintainability 8 | correctness 8, completeness 9, maintainability 6 |

- **Winner F.** F was the only build that kept records stored under the old key readable. The owner
  had ruled that in scope after C had launched, so C never saw that ruling. F was also the only build
  whose agent-tool client carried the conflict reason back.
- **Against F:** 9 dead spec-test duplicates and the 3 red tests.
- **After the verdict:**
  - F was sent back to flow3.
  - After the three "fix" answers, flow3 went straight to the gate without a fix round. The gate then
    listed them as "you answered fix, and it was not done" while still saying ready.
  - The orchestrating session's subagents fixed 6 remaining gate items (wording, a comment, a shared
    test helper, a test name, whitespace). The full check then passed (6,667 tests).
  - At merge, F's diff was code +737/-54 and tests +1,715/-304.

### A-2: a scheduled item stayed flagged as late after the related record was saved (medium)

C built A-2 in one go. F split it at its plan-split card, and then split one child again:

| Part | What | Cost | Active min | Person wait (min) | Lines at merge |
|---|---|---|---|---|---|
| C, whole ticket | one build | $4.58 | about 18 | none | +759/-53, 8 files, 13 new tests; full check 6,624 pass |
| F, A-3 | first code child | $51.88 | 87.7 | 393.0 | code +1,210/-143, tests +2,931/-364 |
| F, A-4 | planned only, then split again | $19.95 | not recorded | not recorded | none |
| F, A-5 | second code child | $22.69 | 78.2 | 318.5 | code +486/-127, tests +1,145/-23 |
| F, A-6 | docs child (light path) | $9.11 | 17.1 | 451.5 | +26/-6, tests +100 |
| F, total | | $103.63 | 183.0 plus A-4 | 1,163.0 plus A-4 | |

C's report listed 6 places where it departed from the plan.

F needed outside help on every child (`outside_help` rows in `data/ab-round2-aliased.jsonl`):

- **A-3.** Its fixer was blocked on a test-helper edit and on 7 test files that needed a new argument;
  the orchestrating session's subagents made those edits with no assertion changes. Subagents also
  aligned 4 spec tests to the owner's ruling and fixed a clashing spec test.
- **A-4.** flow3 has no per-ticket base. The parent ticket stayed open after A-3 merged into the
  feature branch, so A-4 stopped on its dependency. Issues were closed and the repo's base setting
  switched by hand.
- **A-5.**
  - A spec test expected a wrong clock offset for one region; the orchestrator checked the time-zone
    database and gave a direction.
  - The orchestrator committed two type-only fixes in test files the fixer may not edit, and gave one
    fact about attribute order.
  - A subagent resolved a merge conflict.
  - Implement stopped after two judge rounds (about 4 hours) with 4 spec tests red, and was resumed.
  - The gate said ready twice while the full check was red (8 failures, then 3). Both were corrected
    inside flow3.

**Code round, one judge** (X = C, Y = F as A-3 plus A-5; docs removed from both; rubric v1 without
S1-S4):

| Gate or score | C | F |
|---|---|---|
| G1 acceptance (5 items) | 2 met, 2 partly, 1 not met | 3 met, 1 partly, 1 not met |
| G2 correctness | 4 defects | 1 open question, checked afterwards and cleared |
| G3 nothing hidden | fail (minor) | pass |
| G4 checks | not run | not run |
| G5 no unrelated files | pass (7 files) | pass with a scope note (45 files) |
| S5 simplicity | 3 | 1 |
| S6 test value | 2 | 1 |
| S7 test cost | 1 | 1 |
| S8 maintainability | 2 | 2 |
| Size, code | +352/-49 | +933/-204 |
| Size, tests | +391/-3 | +2,357/-79 |

- **Winner F**, confidence medium-high.
- C's four defects:
  - a repeat write re-closed an item the user had reopened;
  - an item of another kind could be closed;
  - a stop word could be the only matching word;
  - the close was not in the same transaction as the save.
- Against F:
  - duplicate test pairs;
  - a 20 ms sleep in a test;
  - a direct database update that bypasses history. It was checked afterwards and is not a bug,
    because nothing caches the state.
- Best idea to port from C: tell the user, before saving, which item will be closed.
- The judge's own caveat: F had the owner's later rulings and the orchestrator's factual help; C had
  neither.

**Docs round, one judge** (P = F, Q = C):

- **Winner F.** F amended three of the app's decision records and the glossary, consistently, with
  one false claim introduced while fixing a review finding.
- C amended one record and left another contradicting it. C was easier to read and had fewer errors
  per line.
- Neither documented the owner's decision on backfilling old records.
- F's docs child had 3 owner answers that C never got.

The aliased judge summaries are in `data/judging/private-app-A-judges.md`.

### Cards (round 2)

Counts are rougher than in round 1, because some answers were given in batches.

- **A-1:** 4 owner cards and 1 orchestrator card.
- **A-2 parent:** 1 split card.
- **A-3:** about 17 owner cards. Three restated rulings already on record, and the plan-split card
  came back on the child.
- **A-4:** a further split card.
- **A-5:** 8 owner cards, including 3 test-edit cards where flow3 offered only "apply loosely" or
  "keep and stall".
- **A-6:** 3 owner cards. flow3 read "fix it in this ticket" as a code fix, re-asked, and then stopped
  at its question-round cap.

## Hypotheses (from `data/HYPOTHESES.md`, rules fixed before the runs)

| Id | Hypothesis | Outcome | Evidence |
|---|---|---|---|
| H1 | On small tickets C matches H and F at a third of their cost or less. | **Supported** | C won all 3 small pairs, 6 of 6 verdicts, at 10% to 27% of the cheaper other arm. |
| H2 | On mediums, H's extra rounds catch a real defect C misses. | **Refuted** | H beat C on 0 of 2 mediums. On #942 both shipped the same wrong active-time figure; on #919, the same deletion behaviour. |
| H3 | H and F add 3 times C's test lines or more, with no extra real catches. | **Partly supported** | F wrote 3 times or more on all 4 round-1 tickets, H did not. "No extra catches" held only on the smalls: on the mediums F's tests and review caught real defects. |
| H4 | flow3 asks at most 2 owner cards per ticket, none mechanical. | **Refuted** | Orchestrator-answered cards on all 4 round-1 tickets; 7 to 9 owner cards on the mediums; plan-split cards, duplicates and re-asks. Round 2 was worse. |
| H5 | One batch expert review over merged cowboy PRs finds as much as per-PR reviews, for less. | **Untested** | Round not run. |
| H6 | An epic built as cowboy sub-tickets on a feature branch, plus one expert review, is as good as flow3 per ticket, with less human time. | **Untested** | Round not run. Round 2 used a feature branch, but not this design. |
| H7 | Human time per ticket: C less than F less than H. | **Partly supported, weak** | C was lowest. F needed more owner attention than H, the reverse of the prediction. Owner minutes were never timed; this rests on card counts. |

## Not measured

- Owner minutes.
- Plan-writing time and cost for C and H.
- Judge and orchestrator cost.
- Escapes after merge.
- Repeat builds of the same arm on the same ticket.
