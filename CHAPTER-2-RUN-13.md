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
