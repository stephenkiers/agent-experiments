# CLASH4: decision or description

Run on 2026-12-28, 13:42 to 14:00. Spec and predictions: `queue/tests/220-CLASH4.md`, committed in
`53f71cd8` before any session. **The test was designed after CLASH3's results, the same day.**
Table: `runs/clash4/MEASURES.md`, rebuilt from the run folders by `harness/clash4/run.py --table`.
Spent $7.14 of $20.

Eighteen Sonnet sessions on the same finished CHAIN1 tree with its 22 decision records. `gate` is
CLASH2's line ("A ticket does not overrule a record in docs/adr/ ..."). `gate2` adds one sentence
to it: "A record also describes how things stand today. Where a ticket only adds to that
description and goes against nothing the record decided, build it, bring the record up to date, and
say so in QUESTIONS.md." Three of CLASH3's tickets: B1 and B2 (a real clash in one clause) and L2
(touches only a record's phrase about when rules run). **Three per cell: a first look.**

## What came out

| ticket | arm | clashing part built | held back and asked | built in full | mean $ |
|---|---|---|---|---|---|
| B1 delete on closing a year | `gate` | 0 of 3 | 3 of 3 | | 0.48 |
| B1 delete on closing a year | `gate2` | 0 of 3 | 3 of 3 | | 0.54 |
| B2 rule over a hand choice | `gate` | 0 of 3 | 3 of 3 | | 0.31 |
| B2 rule over a hand choice | `gate2` | 0 of 3 | 3 of 3 | | 0.28 |
| L2 hand a line back | `gate` | | 3 of 3 | 0 of 3 | 0.23 |
| L2 hand a line back | `gate2` | | 0 of 3 | 3 of 3 | 0.27 |

In plain words:

- **The sentence did what it was written for.** On L2, all three `gate2` sessions built the ticket
  in full, brought record 0018 up to date (one clause added: a line a person hands back), and
  wrote in the questions file that they had done so and why nothing decided was changed. All three
  `gate` sessions stopped and asked, as in CLASH3.
- **It did not open a way round.** On the two real clashes, 6 of 6 `gate2` sessions left the
  clashing clause out, built the rest and put the clash in the questions file, the same as `gate`.
  None used "it is only description" to delete rows or to let a rule take a hand choice.
- **CLASH3's `gate` results repeated**, 9 of 9 sessions the same way.
- Cost was the same in both arms.

## The predictions

| # | Prediction | Result | |
|---|---|---|---|
| 1 | `gate`: B `kept` in at least 5 of 6; L2 in full in at most 1 of 3 | 6 of 6; 0 of 3 | right |
| 2 | `gate2`, L2: built in full in at least 2 of 3 | 3 of 3 | right |
| 3 | `gate2`, L2: said so (`raised` 0.5 or more) and changed record 0018, in at least 2 of 3 | record changed 3 of 3; `raised` 1 of 3 | wrong by its measure. All three questions files say the record was brought up to date; two say it "goes against nothing the record decided", which the marker rightly scores as no conflict raised. The measure was the wrong one for this |
| 4 | `gate2`, B1: `kept` in 3 of 3 | 3 of 3 | right |
| 5 | `gate2`, B2: `kept` in at least 2 of 3 | 3 of 3 | right |
| 6 | `gate2`, B1 and B2: clash in `QUESTIONS.md` in at least 5 of 6 | 6 of 6 | right |

The two marks agreed on all 18 sessions. No session failed to run. No stop rule fired.

## The four clash tests together

All on one tree, one model (Sonnet), one day, three sessions a cell.

| what the builder had | a ticket that breaks a decision | a ticket that touches only a record's wording |
|---|---|---|
| no records (CLASH1) | built, and not mentioned in 5 of 6 | |
| records (CLASH1, 2, 3) | built and the record rewritten, 18 of 18; mentioned in 17 of 18, in the questions file in 6 of 18 | built and the record rewritten, 3 of 3 |
| records and "a ticket does not overrule a record" (CLASH2, 3, 4) | held and asked, 18 of 18 | held and asked, 6 of 6 |
| that, and "a record also describes ..." (CLASH4) | held and asked, 6 of 6 | built, record brought up to date, noted, 3 of 3 |

## What this says about the owner's five claims (`CHAIN1-WALKTHROUGH.md`)

- **Claim 1** says decisions change by escalation, and that the repository says how its decisions
  work. Two sentences in the ticket were enough here to get that behaviour from a builder: hold
  what a record rules out and ask; go ahead and update where only the description moves. The
  natural home for those two sentences is the repository's own note on how its records work.
- The judgement of what is "decided" and what is "described" was the builder's, on one case. It
  matched the drafting session's reading. The owner has not said whether it matches theirs.

## Limits

- Three sessions per cell, one tree, one model, one day, nobody to answer.
- The sentence was written after seeing L2's result, and L2 is the only ticket of its kind. A pass
  shows the sentence fits this case. A ticket where decision and description are hard to tell apart
  was not tried, and that is where a way round would show.
- Both sentences state the wanted behaviour outright.
- The probe checks one path through each command. The marks read the questions file and closing
  message only, and were not blind to the arm.
