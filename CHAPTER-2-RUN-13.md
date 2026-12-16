# Chapter 2, run 13 (Q1): eight small changes in a row

Written before any run. Results are added at the end; wrong predictions stay.

## Question

Every chapter 2 build so far was scored once, the moment it was finished. Real code is changed
afterwards, by agents that did not write it. Two things are asked here:

1. When a plain agent makes eight small changes in a row to a clean, working service, what happens
   to the code: do earlier behaviours break, does it grow faster than it needs to, does copied
   code pile up?
2. Does one bounded review-and-clean step after each change make a measurable difference, and what
   does it cost?

This is also the missing instrument N8 from `NEXT-EXPERIMENTS.json` (change rounds for chapter 2):
the tickets, the hidden checks per change, the reference and the seeded-bug check are its
deliverables.

## The instrument

**Starting tree.** The stored build `runs/ch2/0019-s2-ceiling-r2/build`: a Sonnet build made with
the full decision record. It passes all 46 hidden product checks, has 1,569 lines of code and 308
lines of tests (14 tests), no copied blocks, and an Opus judge gave it 3 / 4 / 3 / 4 (14 of 20) on
2026-12-14. It was chosen because it is the cleanest stored Sonnet build with no failing check, so
anything that breaks later was broken by a change.

**Tickets.** Eight, in `agent-facing/ch2/signup/changes/`, applied in this order: a meeting point
on trips; copy a trip; a member's own list of trips; an organiser edits a member; sign-up closes
some hours before the start (a config setting); a limit on a trip's waiting list; reopen a
cancelled trip (with one email each); club numbers for organisers. They are written the way an
owner files a small ticket: the wanted behaviour and the field names, not the design. Several
touch code an earlier ticket added (copy must carry the meeting point and the limit; export and
import must carry both new fields and still load an old export).

**Hidden checks.** `hidden/ch2/signup/tests/changes.py`, one check per ticket (X1 to X8; parts
fold into their ticket's id). After change n the tree is run against the 46 product checks and X1
to Xn. A product check that fails is a regression.

**Validation, done before any run, no model call:**

| Tree | Product checks (46) | Change checks (8) |
|---|---|---|
| Starting tree | 46 pass | all 8 fail |
| Reference (`hidden/ch2/signup/changes-reference.patch` on the starting tree) | 46 pass | all 8 pass |
| Reference with one seeded bug per ticket (8 trees) | not run | the seeded ticket's check fails, 8 of 8 |

The seeded bugs: an old export no longer gets a default meeting point; copy drops the contacts; the
member's list shows trips they are not booked on; the duplicate-address check is off; hours read
as minutes; the limit is off by one; reopen sends no mail; the numbers count removed members. The
reference adds 147 lines of code (1,569 to 1,716) and no copied block.

## Arms

Both start from the same tree, use a Sonnet builder, and cannot ask anything. Each session is
fresh (no memory of the last one), sandboxed to its work folder, with the ticket as `CHANGE.md`.

| Arm | What happens per change |
|---|---|
| `plain` | One session: make the change, keep everything working, add tests. |
| `tidy` | The same session, then one more fresh session: review the last commit, remove duplication, reuse existing helpers, delete leftovers, change no behaviour, weaken no test, do not rewrite the service. |

One thing differs between the arms: the tidy session. Baseline: `plain`, same day, same harness
(`harness/ch2/q1.py`). Session budgets: $2.50 per change, $1.25 per tidy.

## Measures

After every change: checks passing of those due so far (46 + n), split into regressions and
failed change checks; lines of code; lines of tests; copied blocks and lines (`slop.py`: six or
more near-identical code lines appearing more than once in a file); cost and seconds. At the end:
one blind Opus read of each final tree with the stage 2 rubric (four scores of 1 to 5), and the
number of the builder's own tests.

## Repeats and money

Cap: $35 of new spend (`BENCH_EXP=Q1 BENCH_CAP=35`). One repeat of each arm runs first, both arms
at once. A second repeat of each runs only if the first `plain` sequence cost under $8 and the
money left covers a second pair. If $35 cannot fund one full pair, the script is cut to five
changes; an arm is not dropped. Whichever happens is recorded here.

With one or two repeats per arm this is a first reading, not a settled result. Differences are
read against what two sequences of the same arm show, where there are two; where there is one, a
difference is only reported, not claimed.

## Predictions

Made on 2026-12-16 before any run.

1. **Regressions are rare.** In `plain`, at most 1 of the 46 product checks fails at any stage.
   The starting tree has tests and a contract, and the changes are additive.
2. **Change checks are where it fails.** `plain` ends with 1 to 3 of the 8 change checks failing,
   mostly corners the ticket states once (an old export still loads; copy carries the limit).
3. **It grows faster than it needs to.** `plain` adds 250 to 400 lines of code against the
   reference's 147.
4. **Copied code stays low.** `plain` ends with 0 to 2 copied blocks. Eight changes on a tidy tree
   are too few for copies to pile up.
5. **The tidy step shrinks the code a little and changes nothing else that can be measured.**
   `tidy` ends with 5 to 15% fewer added lines than `plain`; checks passing within 1 of `plain`;
   judge total within 1 point of `plain` (of 20).
6. **The tidy step costs 40 to 70% more** than `plain` in money and about as much more in time.
7. **The tidy step does not cut failures.** `tidy` has no fewer stages with a failing check than
   `plain`. (Whether a tidy session itself broke something cannot be seen directly: the tree is
   scored once per change, after both sessions.)
8. **The judge does not see erosion.** Both final trees score within 1 point of the starting
   tree's 14 of 20.

The hypothesis this was commissioned to test is the opposite of 5 and 8: that code quality erodes
over a run of changes and a cleaning step holds it. My prediction is that eight changes on a clean
base are too few to show either.

## Limits known before the run

- One product, one starting tree, one builder model, eight tickets written by the experimenter,
  who also wrote the reference and the checks.
- The reference was written by hand, not by a builder; it shows the checks can all pass, not what
  a good agent would write.
- One check per ticket. A change check covers the ticket's stated behaviour, not every corner.
- The starting tree was built with the full decision record and carries `DECISIONS.md`; the change
  builders can read it. A tree built from less would be a harder start.
- Ticket 6's field is called `reserve_limit`, not a name with "waiting" in it, because product
  check C10 forbids any key containing "wait" in a member's view of a trip. The ticket says so
  only by giving the field name.
- The judge's scores on one tree move by about a point between reads.

## Interrupted, and what changes (written 2026-12-16 before the remaining runs)

Repeat 1 of both arms finished (runs 0317 and 0318). Repeat 2 (runs 0319 and 0320) was stopped by
hand part-way, at the owner's request, to free the machine for other work; `plain` had reached
change 4 and `tidy` change 3. Those two runs are kept as stopped and are not scored.

Two departures from the plan above, both decided after seeing repeat 1 and flagged as such:

- **Repeat numbers.** The stopped repeat is redone as repeat 3, so the stopped folders keep their
  label.
- **One more repeat than planned.** A `plain` sequence cost $1.38 and a `tidy` one $2.07, about a
  fifth of what the $8 line allowed for, so a further pair (repeat 4) runs as well if the $35 stop
  still covers it. That gives three complete pairs where the plan said one or two. The arms,
  prompts, tickets, checks and predictions are unchanged.

## Results (2026-12-16)

Three complete pairs (repeats 1, 3 and 4), six sequences of eight changes, 48 change sessions and
24 tidy sessions. Spent $13.47 of the $35 stop, the two stopped runs included. Full tables:
`python3 harness/ch2/q1_report.py`.

**Finding.** Eight changes in a row on a clean, tested base did not erode it, and a tidy session
after every change bought nothing that could be measured. It cost 38% more.

| Run | Checks passing at the end (of 54) | Product checks broken at any stage | Change checks failed | Code lines added (reference 147) | Test lines at the end (start 308) | Copied blocks | Judge (of 20, start 14) | Cost | Seconds in sessions |
|---|---|---|---|---|---|---|---|---|---|
| 0317 `plain` r1 | 53 | 0 | X4 | +191 | 704 | 0 | 15 | $1.38 | 266 |
| 0322 `plain` r3 | 53 | 0 | X4 | +179 | 749 | 0 | 15 | $1.60 | 285 |
| 0323 `plain` r4 | 53 | 0 | X4 | +183 | 721 | 0 | 14 | $1.45 | 242 |
| 0318 `tidy` r1 | 54 | 0 | none | +189 | 790 | 0 | 15 | $2.07 | 391 |
| 0321 `tidy` r3 | 53 | 0 | X4 | +195 | 715 | 0 | 15 | $2.10 | 375 |
| 0324 `tidy` r4 | 53 | 0 | X4 | +193 | 628 | 0 | 14 | $1.96 | 331 |
| **`plain` mean** | 53.0 | 0 | 1.0 | +184 | 725 | 0 | 14.7 | $1.48 | 264 |
| **`tidy` mean** | 53.3 | 0 | 0.7 | +192 | 711 | 0 | 14.7 | $2.04 | 366 |

- **Nothing that worked before was broken.** All 46 product checks passed after every one of the
  48 changes, in both arms.
- **One corner was missed by five of the six sequences, the same one each time.** Change 4 lets an
  organiser correct a member's email address and refuses an address "another member already uses".
  Five builds also refused the address of a member who had been removed. The ticket does not say
  which way that goes; the check and the reference patch free the address. Seven of the eight
  change checks passed in every sequence. The failure stayed to the end in all five: no later
  change touched it.
- **The code grew by about a quarter more than the reference patch,** 179 to 195 lines against
  147, in both arms. No copied blocks appeared in any tree.
- **Tidy sessions moved lines without removing any.** Over 24 tidy sessions the commits added
  about as many lines as they took out (a typical one: +9, −8); three made no change. The `tidy`
  trees ended 8 lines longer than the `plain` ones, which is inside the spread between builds.
- **The judge saw no difference and no erosion:** 15, 15, 14 in each arm against 14 at the start.
- **Tests more than doubled in both arms** (308 lines to 628–790) without being asked for.
- A tidy session cost about $0.08 and took about 13 seconds per change; the rest of the extra
  cost was the build sessions themselves costing more in the `tidy` arm's trees.

### Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | Regressions rare: at most 1 product check fails at any stage in `plain` | Held. None failed. |
| 2 | `plain` ends with 1 to 3 change checks failing | Held at the low end: 1 in each. The corner was not one of the two I named. |
| 3 | `plain` adds 250 to 400 lines against 147 | Wrong. It added 179 to 191. |
| 4 | 0 to 2 copied blocks in `plain` | Held. 0. |
| 5 | `tidy` ends with 5 to 15% fewer added lines; checks within 1; judge within 1 | Lines wrong (4% more, noise). Checks and judge held. |
| 6 | `tidy` costs 40 to 70% more money and about as much more time | Just under: 38% more money, 38% more time. |
| 7 | `tidy` has no fewer stages with a failing check | Held in two pairs. In repeat 1 `tidy` passed everything and `plain` did not; one sequence of six passing the missed corner looks like build-to-build chance, and cannot be tied to the tidy session. |
| 8 | Both final trees within 1 point of the start's 14 | Held. 14 or 15. |

The hypothesis this was commissioned to test (quality erodes over a run of changes and a cleaning
step holds it) found no support here. That is a statement about eight small additive changes on a
tree that started clean with tests and a contract; it says nothing about a long run or a messy
start.

### Departures

- Repeat 2 was stopped by hand and is not scored; it was redone as repeat 3.
- Repeat 4 was added after seeing repeat 1's cost. Arms, prompts, tickets and checks unchanged.

### Limits

- Three pairs, one product, one starting tree, eight tickets, Sonnet builders.
- The one failing check turns on a corner the ticket leaves open. Read as "the builder guessed
  the other way", the count of real misses is 0 of 48 changes; read as written, 5 of 6 sequences.
- One check per change. Behaviour no check covers could have broken unseen.
- The tree is scored once per change, after both sessions, so a tidy session's own effect on the
  checks cannot be separated from the build session's.
- Line counts measure size, not clarity; the judge's score moves by a point between reads.
- The tickets, checks and reference were written by the runner.
