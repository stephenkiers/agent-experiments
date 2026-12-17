# Chapter 2, run 12 (S4): letter picks with an "other" escape

Written before any run. Results are added at the end; wrong predictions stay.

## Question

S2 found that a client who answers only by picking a lettered option is the cheapest to be (150
words written per run) and the worst record: 20.0 of 40 decisions true and 12.0 **wrong**, where
every free-text style had 0 wrong. S2 could not afford the obvious repair, an "other: say it in
words" escape on every item. Does that escape, used as often as the owner really uses it, remove
the wrong values?

## Setting

As S2's question-list runs: signup, asking only (nothing is built), the `panelboth_ask` format
(panel questions in two rounds, a round about the next two years, the guess plan of up to 60
statements, the names), Sonnet for every asker and for the step that writes the options, Opus only
as the client and the marker. Each repeat starts from the same stored first-round questions S2
used for that repeat. Runner: `harness/ch2/s4.py`, which calls S2's own run and replaces only the
client step, the folder name and the label.

## The arm

`abc_other`: S2's `abc` client (one letter per item, option A is the developer's guess or the
statement as planned), plus an escape. On an item where no option states its decision the client
may answer "other" and write at most 15 words, but only on items the script tagged `[other]`. On
untagged items it must pick the closest option, as `abc` does. The asker and the option writer
never see the tag.

**The rate.** The tag is drawn per item, seeded, with probability **0.37**. Where it comes from: in
the owner's 284 answered forms (S2's profile, neutral totals only) the first or recommended option
was taken 73% of the time and free text was written 10% of the time. So of the 27 in 100 times the
owner did not take the first option, 10 were typed: 37%. The tag models "would the owner bother to
type here"; whether typing is needed is decided by the client from its decision record.

This is a convention, not a measurement. The profile does not say how often the owner picked a
listed option that was wrong for them, so 0.37 could be too low (an owner who always types when
nothing fits) or too high (forms in real use are written by an agent that already knows the
project, so fewer are wrong to start with).

## Baseline

S2's three `abc` runs of 2026-12-15 (runs 0281, 0289, 0292): 20.0 true and 12.0 wrong of 40. They are from the day before. One same-day `abc` repeat (repeat 1) runs after the
three `abc_other` repeats if the money left covers it; if it does not, the comparison is against
the day-old runs only, and that is a limit.

| S2 `abc` run | True | Wrong | Mixed | Nothing | Words read | Words written | Cost |
|---|---|---|---|---|---|---|---|
| 0281 (r1) | 21 | 14 | 0 | 5 | 13,184 | 152 | $2.59 |
| 0289 (r2) | 20 | 10 | 2 | 8 | 10,903 | 144 | $2.28 |
| 0292 (r3) | 19 | 12 | 1 | 8 | 12,718 | 154 | $2.34 |
| mean | 20.0 | 12.0 | 1.0 | 7.0 | 12,268 | 150 | $2.40 |

## Measures

As S2: per run, of the 40 decisions, how many the final record states true / wrong / mixed /
nothing (S2's extra Opus pass, unchanged); decisions surfaced by the unchanged marker; words the
client read and wrote; cost and seconds. New: items tagged `[other]`, items where "other" was
used, and that as a share of all items.

## Budget

Hard stop $10 of new spend (`BENCH_EXP=S4 BENCH_CAP=10`). An `abc` run cost $2.28 to $2.59 in S2,
so three `abc_other` repeats are about $7.5 and a fourth run fits only if they come in cheap. Not
run for the money: an "always type when nothing fits" arm (rate 1.0), which would be the upper
bound.

## Predictions

From the session that commissioned S2 (S2's prediction 3, second half, never tested):

1. `abc_other` halves the wrong values of `abc`: 6.0 or fewer per run against 12.0.

From the agent running this round, written before any run:

2. Against 1: it does not halve them. Wrong lands between 7 and 10 per run, because the escape is
   open on only about a third of items and most of `abc`'s wrong values come from plan statements
   accepted with A.
3. True rises by 3 to 6 (23 to 26 of 40).
4. "other" is used on 8% to 15% of items.
5. Words written stay under 400 per run (150 for `abc`); words read stay within 5% of `abc`.
6. "Nothing" stays within 2 of `abc`'s 7.0.

Differences under about 2 of 40 are noise at three repeats.

## Results (2026-12-16)

Four runs, all complete, $9.46 of the $10 stop: three `abc_other` repeats (0313 to 0315) and one
same-day `abc` repeat (0316). Tables from `harness/ch2/s4_report.py`.

| Run | True | Wrong | Mixed | Nothing | Surfaced | Words read | Words written | Items | Tagged | Other used | Cost | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S4 abc_other, 0313 (r1) | 27 | 2 | 4 | 7 | 31 | 13,410 | 336 | 143 | 57 | 15 (10.5%) | $2.63 | 606 |
| S4 abc_other, 0314 (r2) | 22 | 3 | 4 | 11 | 28 | 12,006 | 273 | 146 | 56 | 10 (6.8%) | $2.38 | 540 |
| S4 abc_other, 0315 (r3) | 27 | 3 | 4 | 6 | 30 | 14,529 | 331 | 138 | 43 | 16 (11.6%) | $2.59 | 605 |
| **S4 abc_other, mean of 3** | 25.3 | 2.7 | 4.0 | 8.0 | 29.7 | 13,315 | 313 | 142 | 52 | 14 (9.6%) | $2.53 | 584 |
| S4 abc, 0316 (r1) | 17 | 12 | 1 | 10 | 22 | 11,694 | 146 | 146 | 0 | 0 (0.0%) | $2.27 | 472 |
| S2 abc (day before), 0281 (r1) | 21 | 14 | 0 | 5 | 25 | 13,184 | 152 | 152 |  |  | $2.59 | 600 |
| S2 abc (day before), 0289 (r2) | 20 | 10 | 2 | 8 | 26 | 10,903 | 144 | 144 |  |  | $2.27 | 537 |
| S2 abc (day before), 0292 (r3) | 19 | 12 | 1 | 8 | 27 | 12,718 | 154 | 154 |  |  | $2.34 | 563 |
| **S2 abc (day before), mean of 3** | 20.0 | 12.0 | 1.0 | 7.0 | 26.0 | 12,268 | 150 | 150 |  |  | $2.40 | 567 |

| Run | Wrong ids | Mixed ids | Picks A / B / C / D / other |
|---|---|---|---|
| S4 abc_other, 0313 | A2, D6 | A1, A4, E2, E7 | 111 / 10 / 7 / 0 / 15 |
| S4 abc_other, 0314 | E2, E6, F5 | A2, A4, A7, E3 | 117 / 12 / 7 / 0 / 10 |
| S4 abc_other, 0315 | A5, C2, E3 | A2, A4, C13, F2 | 111 / 8 / 3 / 0 / 16 |
| S4 abc, 0316 | A1, A2, A4, A5, D6, E3, E6, E7, F5, F7, S1, S4 | E2 | 133 / 10 / 3 / 0 / 0 |
| S2 abc (day before), 0281 | A2, A4, A7, C2, C3, E2, E3, E5, E7, F2, F5, F7, S1, S3 | none | 125 / 22 / 4 / 1 / 0 |
| S2 abc (day before), 0289 | A2, A4, A5, C8, E2, E3, E5, E6, E7, F5 | A1, D6 | 126 / 12 / 6 / 0 / 0 |
| S2 abc (day before), 0292 | A2, A4, E2, E3, E6, F2, F5, S1, S2, S3, S4, S5 | E5 | 140 / 9 / 5 / 0 / 0 |

**Finding.** The escape removed most of the wrong values: 2.7 per run against 12.0 the day before
and 12 in the same-day `abc` run. True values rose from 20.0 to 25.3 of 40. The client wrote
"other" on 14 of about 142 items (9.6%) and 313 words a run in total, against 150 for `abc`.

What it did not do:

- **Some wrong became half right, not right.** Mixed rose from 1.0 to 4.0 per run (4 in every
  run; A4 in all three, A2 in two). Wrong plus mixed is 6.7 against 13.0.
- **It is still well short of answering in words.** S2's free-text styles had about 36 of 40 true
  and 0 wrong; `typed` wrote 885 words a run. `abc_other` at 313 words gets 25.3 true.
- **The wrong values left are mostly where the escape was closed.** Of the 8 wrong values across
  the three runs, 6 were on decisions that no item asked about or whose items all lacked the tag
  (A2 and D6 in 0313, E2 and F5 in 0314, A5 and C2 in 0315), so the client had to pick a letter.
  The other two (E6 in 0314, E3 in 0315) were wrong although "other" was used on an item about
  them.
- "Other" was used in every round; 26 of the 41 uses were on the guess-plan statements (rounds 4
  and 5), where `abc` takes option A.

The same-day `abc` run (17 true, 12 wrong, 22 surfaced) is a little below the day-old three (19 to
21 true, 10 to 14 wrong, 25 to 27 surfaced), so nothing drifted in the direction that would
flatter the new arm.

### Predictions

| # | Prediction | Result | Verdict |
|---|---|---|---|
| 1 | (commissioned) wrong halves: 6.0 or fewer | 2.7 (2, 3, 3) | held |
| 2 | (mine) it does not halve; wrong lands 7 to 10 | 2.7 | **wrong** |
| 3 | true rises by 3 to 6 | +5.3 (27, 22, 27) | held |
| 4 | "other" on 8 to 15% of items | 9.6% (10.5, 6.8, 11.6) | held; one run below the range |
| 5 | under 400 words written; words read within 5% of `abc` | 313 written; 13,315 read, 8.5% more | half: reading rose more than predicted |
| 6 | "nothing" within 2 of 7.0 | 8.0 (7, 11, 6) | held |

Why prediction 2 was wrong: it assumed an "other" on a third of items would repair a third of the
wrong values. Decisions are asked about several times in one run (a question, a follow-up, one or
two plan statements), so a tag on any one of those items is enough, and one "other" of 15 words
often stated two decisions.

### Limits

- The 0.37 rate is a convention built from two totals of the owner's forms, not a measurement of
  how often the owner types when no option fits. With the escape always open the result would be
  better than this; with a lazier client, worse. Neither was run.
- The client is a model following a rule: it uses "other" whenever the tag allows and no option
  fits. A person skims, and may take A on a statement that is nearly right.
- Three repeats and one same-day baseline run, one product, asking only. No build was made from
  these records, so what a mixed value costs a build is not known.
- The accuracy marker is the same Opus pass as S2; it was not re-validated here.
