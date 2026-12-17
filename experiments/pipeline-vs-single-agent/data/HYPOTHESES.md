# Hypotheses: how much process each ticket size needs

Written 2026-12-11, before any builder-comparison run. Decision rules are fixed here first and
not edited after results arrive; a changed rule gets a new dated line, the old one stays.

The user's framing: "we've been applying our sledgehammer to too many things that need a finishing
nail." Small tickets should get a light builder; the experts (Uncle Bob, Eric, ...) earn their cost
at the epic level, in regular check-ins, not once per PR.

## Arms

- **C**: `/cowboy-coder` (one Opus agent, plan file in, local commits out).
- **H**: `/implement-with-haiku` run headless from the same plan file (Sonnet coordinator, Haiku units,
  every round).
- **F**: flow3 from the issue (plans itself; a known confound, it does not get my plan file).

## Hypotheses and decision rules

| id | Hypothesis | Metric | Decision rule (written before runs) |
|----|-----------|--------|-------------------------------------|
| H1 | On small tickets, C matches H and F on quality at <= 1/3 their cost and time. | Rubric gates G1-G5, rubric total, $ per arm, wall minutes. | If C passes every gate H/F pass and its rubric total is within 2 points of the best arm on both small tickets, at <= 1/3 the cost of the cheaper other arm: small tickets default to C. |
| H2 | On medium tickets, H's adversary and spec-blind rounds catch a real defect C misses. | Defects found by the blind judges or a fixed reviewer pass, present in C's diff and absent in H's. | If H beats C on a real defect in >= 1 of 2 medium tickets, mediums keep H (or F). If not, mediums go to C too, and H's rounds are not paying for themselves. |
| H3 | H and F add >= 3x the test lines and test seconds of C, with no extra real catches. | Added test lines; test-suite seconds for touched suites; catches as in H2. | If true on >= 3 of 4 tickets, file a ticket to cap generated tests in H/F (feeds the test-control work). |
| H4 | After the recent card fixes, flow3 asks <= 2 human cards per ticket, none mechanical. | Cards per F run, split human-judgment vs mechanical (mechanical = I answered it). | Any mechanical card, or > 2 human cards on a small ticket, becomes a flow3 ticket. |
| H5 | Expert review pays off at the batch level: one `/expert-review` over a range of merged cowboy PRs finds as many confirmed design findings as per-PR reviews, at lower cost. | Confirmed findings and $ for one batch review vs the per-PR reviews of the same PRs. | Later round. If batch >= 80% of per-PR confirmed findings at <= 1/2 the cost, move experts to periodic check-ins. |
| H6 | An epic built as cowboy sub-tickets on one feature branch, plus one expert review of the feature branch, is as good as Tower/flow3 per ticket, with less human time. | Rubric on the merged feature branch, human minutes, $. | Later round, after H1-H4. |
| H7 | Human minutes per ticket: C < F < H (H has no human gate headless, so count my handling too). | Minutes the user spent plus minutes I spent steering. | Reported, no rule; it weighs the others. |

## Rounds

1. Builder comparison: 2 small + 2 medium tickets, three arms each (H1-H4, H7). The user approved
   twice the cost for the F arm.
2. Batch expert review (H5).
3. Epic on a feature branch (H6).

Results go in `ab.jsonl` (`"event": "builder"` rows) and a short summary under each hypothesis here.

## Round 1 results (2026-12-12; full write-up in `ROUND1-REPORT.md`)

- **H1 confirmed.** C won both smalls (judges 2/2 each) at 27% of the cheaper other arm, 3-7x faster.
- **H2 rejected.** H beat C on a real defect on 0 of 2 mediums; both shipped the same errors. F won both mediums.
- **H3 partly.** F's tests were 3x+ C's on all 4; H's were not. On the mediums F's extra review and tests caught real defects, so "no extra catches" holds only for the smalls.
- **H4 failed.** Plan-split cards (2), duplicate cards (3-for-1, 2-for-1), round-2 re-asks, a low-stakes card; and the merge gate claimed a pass after running 1 of 4 suites.
- **H7.** C < H < F in human minutes. F's wait on the human is excluded from time comparisons, at the user's direction.
- **Confound.** C and H built from plans that predate the human's card answers. Round 1b: cowboy from F's answered plan vs F.
