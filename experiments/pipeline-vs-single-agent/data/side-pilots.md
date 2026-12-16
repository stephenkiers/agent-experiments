# Two small pilots run alongside the A/B (neutral totals only)

Both pilots were run on 2026-12-15. Their design and results files stay private because they name a
private repository or quote the owner. Only totals that reveal nothing about the private project are
copied here.

## Seats pilot: which plan-panel seats raise what

**Question.** Does the consistency seat (North Star Nick) or the contrarian seat (Contrarian Carl)
change what flow3's plan stage raises?

**Setup.** One invented medium ticket on private repo B (a new opt-in user setting that writes an
extra file after each run). A separate agent wrote a key of 22 items the plan should raise: 8 written
decisions the project had already made (5 of them tempting to get wrong), 6 premise or cost items,
and 8 ordinary items. Contributors never saw the key. Three experts (Security Sage, Danielle the
Designer, Mozart) were picked from the ticket before any run. Experts, Nick and Fragile Feynman (the
stand-in for Nick) ran on Sonnet; Carl and a plain "add what is missing" last seat ran on Opus.
Three repeats. Contributions were isolated, so arms share them. A blind marker scored 27 marks.

**Arm scores** (key items raised, of 22; three repeats; mean):

| Arm | Seats | Repeats | Mean | Written decisions (8) | Premise (6) | Ordinary (8) |
|---|---|---|---|---|---|---|
| experts only | 3 experts | 12, 11, 11 | 11.3 | 4.0 | 1.0 | 6.3 |
| no_carl | experts + Nick | 16, 16, 15 | 15.7 | 7.3 | 2.0 | 6.3 |
| full | experts + Nick + Carl last | 16, 18, 17 | 17.0 | 7.3 | 2.7 | 7.0 |
| carl_parallel | experts + Nick + Carl blind | 19, 18, 18 | 18.3 | 7.3 | 4.0 | 7.0 |
| plain_last | experts + Nick + plain last seat | 18, 20, 18 | 18.7 | 8.0 | 3.3 | 7.3 |
| no_nick | experts + Feynman + Carl last | 16, 16, 14 | 15.3 | 6.0 | 2.3 | 7.0 |

**What each seat added over the seats before it** (per repeat, mean): Nick over the experts 4, 5, 4
(4.3, nearly all written decisions); Feynman over the experts 2, 2, 0 (1.3); Carl last over experts +
Nick 0, 2, 2 (1.3); Carl blind over experts + Nick 3, 2, 3 (2.7, mostly premise); plain last seat
over experts + Nick 2, 4, 3 (3.0).

**Predictions written before the run:** 2 held (full raises 15 to 18; Carl last adds 1 to 2, weakly),
1 had the direction right but missed the size (no_nick), 2 missed (the plain last seat added more than
Carl last; Carl blind added more than 1).

**Owner rating.** The owner rated 40 shuffled, unnamed points (16 in the key, 24 outside it):
35 "act", 3 "later", 2 "ask first", 0 "no". 22 of the 24 points outside the key were "act", so the
key undercounts what the seats raised that the owner values.

**Reading.** Nick is the one seat whose effect is clearly larger than repeat noise (3, 3, 3 lost when
removed). A second look helps, but a blind parallel contrarian or a plain last seat helped more than
Carl placed last. No seat produced points the owner called noise.

**Limits.** One ticket, one repository, three repeats; a difference of about 1.5 of 22 is within
repeat noise. The key is one agent's reading. The Opus seats are compared with Sonnet seats, so "a
seat adds N" may partly be "an Opus seat adds N". One rater, one sitting, no planted bad points.

## R6 step 2 pilot: does cutting a plan into more build sessions change the result?

**Question.** Given one plan, is it better built in one session (k1), three (k3) or five (k5)?

**Setup.** One claude-helpers ticket (a guard and re-ship change to flow3's resume command plus a
process registry; the real merge changed 1,982 lines; the plan had 5 units). One build per arm, in a
sandbox. Measured against 110 held-back checks that the real merge made pass.

| | k1 | k3 | k5 |
|---|---|---|---|
| Sessions | 1 | 3 | 5 |
| Held-back checks passing (of 110) | 43 (39.1%) | 46 (41.8%) | 43 (39.1%) |
| Same, the two spec files only (of 57) | 43 (75.4%) | 46 (80.7%) | 43 (75.4%) |
| Existing checks still passing (of 833) | 833 | 833 | 832 |
| Changed lines (non-test / test) | 478 (265 / 213) | 592 (284 / 308) | 585 (269 / 316) |
| Serious review findings (minor) | 0 (6) | 0 (3) | 0 (9) |
| Final check | green | green | red (2 suites) |
| Build time, minutes | 28.3 | 37.2 | 48.7 |
| Cost, build + cut | $0.57 | $1.07 | $1.23 |

Total spend $3.60. Of 6 predictions, 3 held (k5 cost and time 1.5x or more; k5 had an integration
failure, weakly; k5 wrote 20% more lines, all of it tests), 2 missed, 1 could not be called.

**Reading.** On this ticket, cutting the plan into five did not change what got built: the non-test
code was the same size and passed the same held-back checks. It cost about twice the money and 1.7
times the time.

**Limits.** One ticket, one build per arm. The plan covered only about half of what merged (53 of the
110 held-back checks cover work added during the real review, and no arm passed any). Every arm built
500 to 600 lines, so this tested a medium ticket, not a large one. The sandbox blocked `ps`, which the
new registry needs, so part of every arm's shortfall is the sandbox.
