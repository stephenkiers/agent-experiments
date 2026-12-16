# Surveys of 20 recent flow3 runs (aliased)

Two read-only surveys of finished or stopped flow3 runs, done during round 1 to see whether the A/B
pattern (most serious findings in the first review round; many cards not needing a person) held
beyond the four trios. Survey A and survey B were done by two separate agents with slightly different
columns.

Private repositories are aliased. Flow ids, PR numbers and the per-flow findings and human decisions
of private repos are removed. claude-helpers rows keep their issue numbers.

Columns: units = planned units; rounds = review rounds; majors/round = serious findings per review
round, after a rough dedup, as judged by a Sonnet reader who knew which flow it was reading; cards =
cards raised; maj/min/needless = cards that were a major decision or pivot / a minor decision / not
needing a person; enough = whether the ticket text was enough to build from.

## Survey A (10 runs)

| Flow | Repo | Outcome | Files | Lines | Units | Rounds | Majors per round | Cards | Maj/min/needless | Enough | USD | Active min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B-1 | private repo B | merged | 1 | 140 | 2 | 2 | 0, 0 | 1 | 0/1/0 | partly | 1.30 | 26.9 |
| #609 | claude-helpers | merged | 33 | 4042 | 9 | 3 | 3, 3, 3 | 42 | 6/6/30 | partly | 51.19 | 450.0 |
| #688 | claude-helpers | merged | 26 | 1060 | 7 | 3 | 0, 1, 3 | 21 | 3/6/12 | partly | 40.36 | 237.3 |
| #608 | claude-helpers | merged | 23 | 2911 | 7 | 4 | 3, 0, 1, 1 | 10 | 3/4/3 | partly | 23.70 | 228.6 |
| B-2 | private repo B | at review gate, no PR | 28 | 1562 | 7 | 1 | 6 | 10 | 3/3/4 | partly | 39.38 | 106.2 |
| #638 | claude-helpers | merged | 12 | 1298 | 6 | 4 | 2, 3, 2, 4 | 13 | 5/4/4 | partly | 25.85 | 330.5 |
| B-3 | private repo B | merged | 17 | 512 | 3 | 5 | 0, 0, 0, 1, 0 | 10 | 2/2/6 | partly | 10.25 | 52.6 |
| B-4 | private repo B | merged | 25 | 3787 | 2 | 3 | 3, 2, 2 | 26 | 5/6/15 | core yes, edges no | 61.65 | 237.7 |
| B-5 | private repo B | merged | 50 | 7295 | 10 | 3 | 1, 2, 1 | 50 | 5/12/33 | partly | 73.23 | 141.2 |
| B-6 | private repo B | stopped at fix (budget ceiling), PR open | 51 | 7376 | 9 | 3 | 7, 0, 0 | 21 | 5/6/10 | partly | 75.42 | 201.3 |

Totals: about $402 and about 2,012 active minutes. No plan-split card in any of these flows.

## Survey B (10 runs)

| Flow | Repo | Outcome | Files/lines | Units | Rounds | Findings per round | Majors per round | Cards | Maj/min/needless | Enough | USD | Active min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| #691 | claude-helpers | merged | 17/1855 | 5 | 3 | 57, 36, 22 | 4, 2, 2 | 19 | 3/5/11 | partly | 42.08 | 782 |
| #662 | claude-helpers | merged | 14/1089 | 4 | 3 | 58, 30, 36 | 4, 2, 1 | 18 | 2/3/8 | partly | 45.17 | 675 |
| #918 | claude-helpers | merged | 169/1624 | 10 | 2 | 42, n/a | 4, n/a | 13 | 3/2/6 | mostly | 33.78 | 296 |
| #818 | claude-helpers | not merged, parked at fix | 8/2688 | 6 | 2 | 21, n/a | 1, n/a | 9 | 1/1/7 | yes | 11.98 | 50 |
| #820 | claude-helpers | merged | 24/1982 | 5 | 4 | 54, 53, 74, 39 | 4, 4, 4, 3 | 24 | 3/4/13 | partly | 56.62 | 232 |
| A-7 | private app A | merged | 21/2253 | 8 | 3 | 51, 38, 26 | 4, 3, 2 | 17 | 3/1/9 | partly | 40.92 | 97 |
| A-8 | private app A | stopped at fix, conflict, no PR | 79/8182 | 14 | 2 | 92, 43 | 8, 3 | 44 | 6/4/11 | no | 62.69 | 144 |
| A-9 | private app A | merged outside flow3 | 32/4018 | 11 | 3 | 47, 38, 38 | 4, 3, 2 | 18 | 3/1/14 | yes (over-specified) | 54.09 | 99 |
| B-7 | private repo B | merged outside flow3, budget stop | unknown | 13 | 3 | 89, 47, 40 | 8, 2, 2 | 41 | 6/3/17 | partly | 79.08 | 248 |
| B-8 | private repo B | stopped at budget ceiling, no PR | 25/1915 | 6 | 3 | 37, 28, 23 | 3, 3, 2 | 11 | 0/3/8 | mostly | 40.74 | 68 |

Totals: $467.15 and 2,691 active minutes.

## Pooled (20 runs)

- Serious findings by review round, summed over both surveys (rows above): round 0 held 69, round 1
  33 (17 flows reached it), round 2 27 (15 flows), round 3 9 (4 flows), round 4 0 (1 flow). Round 0
  held 69 of 138 (50%). Later rounds averaged 1.9, 1.8 and 2.2 per flow that reached them (the
  round-1 report rounds round 1 to 1.7) and did not fall to 0.
- 418 cards in total: 221 (53%) did not need a person, 67 were major decisions or pivots.
- About $869 spent.
- 2 of 20 tickets were judged fully enough to build from.

## Patterns the surveyors wrote down

- Serious findings come mostly from round 0. Later-round serious findings are mostly new problems in
  fixes made in an earlier round, or branch-bundling noise. Flows that reach later rounds are
  self-selected: they still had findings.
- Owner pivots cluster in tickets about product behaviour or tickets that leave an explicit choice.
  Tooling tickets with long text naming the files needed fewer pivots but raised many beyond-scope cards.
- Needless cards: duplicate findings asked again (one flow had 8 cards for one issue), test-edit
  approvals, "file it" rubber stamps.
- Cost and time grow with files changed and ticket size, not with review rounds alone. One flow hit
  the $40 budget ceiling.
