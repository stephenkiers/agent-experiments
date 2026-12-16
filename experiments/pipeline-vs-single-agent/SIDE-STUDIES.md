# Side studies

These were run during the experiment to answer questions the paired runs raised. Two of them are
already published elsewhere in this repo and are linked, not repeated.

## 1. Does a bigger change let more mistakes through? (719 reviews)

Retrospective, written 2026-12-15, built from stored review and flow history. It covers 719 first
reviews of a change with known diff size, plus 175 classic-flow and 54 flow3 records, across
claude-helpers and five private repositories. Full results: `data/size-vs-findings/RESULTS.md`.
Tables: `tables.md`. Data: `data.csv`, aliased and with hashed ids.

What the data says:

- **Bigger changes get more serious findings per change.** The top quarter by diff lines got about 6
  times the serious (critical plus high) findings of the bottom quarter: 2.39 against 0.36 per
  change, n = 719. This holds before October and from October on.
- **Serious findings per 100 lines fall as changes grow, and never rise.** The bottom quarter had 0.40
  per 100 lines and the top quarter 0.06.
- **Diff lines is the best single predictor** of serious findings (Spearman +0.35 pooled; +0.49 before
  October, +0.43 from October). Files touched is weaker. Planned units and plan decisions are no
  better than diff lines where they are recorded.
- **Fix rounds barely move with size** in the classic flow: 0.73 in the smallest quarter, 0.82 in the
  largest (n = 175). In flow3, check failures and hard stops are about 3.5 times higher in the
  largest quarter, but n is 14 per quarter.
- **Escapes show no link to size**, but only 14 of 224 merged PRs had a later fix PR citing them, too
  few to trust.

What it cannot say:

- It cannot say whether bigger changes let more mistakes through. Almost every outcome here is a
  mistake review caught. Falling density fits two opposite stories: big changes are cleaner per
  line, or review catches a smaller share of a big diff.
- One hint points to the second story. Total findings per change stop growing above about 3,200
  lines (31 per change at 3,201 to 6,400 lines, 32 above that) while lines keep growing. That looks
  like a reviewer ceiling. This is an inference, not a measurement.
- Owner minutes are not recorded anywhere.

Relevance here: findings that review catches grow with size, so a single agent on a large ticket has
more to miss. That fits sending large tickets to a split or a review, and it does not contradict
sending small ones to one agent.

## 2. The 20-run flow3 surveys

Two read-only surveys of 20 recent flow3 runs (9 claude-helpers, 3 private app A, 8 private repo B):
`data/round1/surveys-aliased.md`.

- Round 0 of review held 69 of 138 serious findings (50%). Later rounds did not fall to zero: they
  averaged about 2 per flow that reached them. Many later findings were problems in an earlier
  round's fixes.
- 418 cards, of which 221 (53%) did not need a person, and 67 were major decisions or pivots.
- About $869 in total.
- Only 2 of 20 tickets were judged fully enough to build from as written.
- The owner's pivots clustered on tickets about product behaviour and tickets that left a choice
  open. That fits the A/B finding that, on mediums, the owner's answers decided the winner.

## 3. Seats pilot: which plan-panel seats raise what

One invented medium ticket on private repo B, three repeats, a 22-item key written by a separate
agent, and a blind marker. Neutral totals are in `data/side-pilots.md`.

- The consistency seat (North Star Nick) added about 4 of 22 key items, the same ones each repeat,
  nearly all decisions the project had already written down. It is the one effect clearly larger
  than repeat noise.
- A second look helped, but the contrarian placed last (Carl) added the least of three ways tried
  (1.3). The contrarian working blind in parallel added 2.7, and a plain "add what is missing" seat
  added 3.0.
- The owner rated 40 pooled points and called none of them noise.

## 4. Does cutting one plan into more build sessions help? (R6 step 2)

One claude-helpers ticket, built in 1, 3 and 5 sessions from the same plan. Neutral totals are in
`data/side-pilots.md`.

- The non-test code was the same size in all three, and passed the same held-back checks (39% to
  42% of 110; 75% to 81% of the two spec files).
- Five sessions cost about twice as much as one and took 1.7 times as long, and added about 100
  more lines of tests.
- One build per arm, and the plan covered only half of what the real merge did.

## 5. Builder models and client style (already published)

- **Which model should build from a good plan**: [`../../R12-RESULTS.md`](../../R12-RESULTS.md).
  Opus built the best version of 4 of 5 tickets at about 3 times Sonnet's cost; Haiku won none.
  This is why C uses Opus.
- **Can Opus be used only where it pays**: [`../../R13-RESULTS.md`](../../R13-RESULTS.md).
- **Does the way the client replies change what planning picks up**:
  [`../../CHAPTER-2-RUN-10.md`](../../CHAPTER-2-RUN-10.md), summarised in
  [`../../EVIDENCE.md`](../../EVIDENCE.md).
