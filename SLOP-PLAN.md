# Measuring slop

Written on 2026-12-15, before any measurement.

## What slop means here

The owner's definition: code that will rot sooner, or that takes the product down a route it is
not meant to go. It is not what the owner would have written. The owner's example: asked to move a
button, the builder makes a new copy in the new place, leaves the old one, and reuses none of what
was already there.

From that, four kinds, each checkable in a build:

| Kind | What it looks like |
|---|---|
| copy instead of reuse | the same logic written twice or more; a new helper beside an existing one that does the job |
| left behind | code nothing calls or reaches; an old way kept beside the new way |
| not asked for | a feature, option, layer or setting nobody asked for and no decision needs |
| second way | two ways of doing one thing in the same build (two validators, two error formats, two stores) |

## Part A: the builds this bench already has

**Material.** Every stored stage 2 build of the first product (about 85) and the second (15).
These were built from nothing, so "reuse what was already there" can only show as reuse inside
the build. Part B and the planned run of small changes to an existing build (N8) cover the rest.

**Measures.**

1. *Size for the result.* Lines of code, and lines per decision matched.
2. *Code no check needs.* Each function is removed in turn (its body replaced so it fails if
   called) and the hidden checks are re-run. If every check still passes, nothing the bench tests
   needed that function. The share of functions and of lines like this is the "dead weight". It
   over-counts: a function can matter and have no check. It is a ceiling, not a verdict.
3. *Copies.* Blocks of six or more near-identical lines that appear more than once in a build.
4. *A blind reader's list.* One Opus reader per build, given the code, the request and the four
   kinds above, lists each case with file and line. It is not told the arm or the model.
5. *The owner's rating.* A shuffled sample of about 30 of the reader's cases, with the code shown,
   no arm or model named. The owner marks each: **slop** (I would not have written this and would
   want it gone), **harmless**, or **want** (I would keep it).

**Comparisons**, all on builds already made: planning against none (`floor`, `one`, `panel`,
`panelnames`, `ceiling`); Haiku against Sonnet from the same record; before and after a fix pass.

### Predictions (part A)

1. Lines of code go up with planning: `panelnames` and `ceiling` builds are at least 25% longer
   than `floor` builds, and lines per matched decision go down.
2. Dead weight (share of functions no check needs) is 10% to 25% in every arm and does not differ
   between arms by more than 5 points.
3. Haiku builds have more copies and more reader cases per 1,000 lines than Sonnet builds from the
   same record.
4. A fix pass adds lines and does not reduce reader cases.
5. The most common kind in the reader's lists is "not asked for"; "left behind" is rare, because
   nothing existed before the build.
6. The owner marks under half of the sampled cases as slop.

## Part B: a few real changes

A handful of merged changes from real repositories, where code existed before the change. The same
blind reader also gets the repository as it was before the change, so it can say what should
have been reused or removed. The owner rates the cases the same way. Results from private
repositories stay private; only counts with no names are copied here.

**Prediction (part B).** Real changes show "copy instead of reuse" and "left behind" at least
twice as often, per 1,000 changed lines, as the from-nothing builds in part A.

If A shows a difference between arms and B agrees or disagrees in an interesting way, more follows.
