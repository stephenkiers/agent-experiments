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
