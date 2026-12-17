# Round 1 report: which builder for which ticket size

Written 2026-12-12. Data: `ab.jsonl` (builder, builder_outcome, recompute_active, stage_breakdown rows),
`cards.log`, judge briefs and outputs in the session scratchpad. Rules: `HYPOTHESES.md` (fixed before the runs).

## Bottom line

1. **Small, well-specified tickets: use the cowboy.** It won both, judged by two blind judges, at about a
   quarter of the cost of the next-cheapest arm and 3-7x faster.
2. **Medium tickets with open decisions: flow3 won both**, but at 10-17x the cowboy's cost. The deciding
   factor was behaviour the human settled through cards while flow3 was planning and reviewing. The cowboy
   and Haiku arms never saw those answers. So this round shows that the decisions matter. It does not yet
   show that flow3 is the only way to get them.
3. **The Haiku pipeline (H) won nothing.** It was slower than C on every ticket and more expensive, and it
   never caught a defect that C missed.
4. **flow3 still stops too often** (H4 failed), and its merge gate once claimed a pass it had not run.

## Results per ticket

| Ticket | Size | Winner (judges) | Active min C / H / F | USD C / H / F | F review rounds |
|---|---|---|---|---|---|
| #955 | small | C (C, C) | 4 / 32 / 24.6 | 0.75 / 2.91 / 2.80 | 1 |
| #921 | small | C (C, C) | 7 / 46 / 19.7 | 0.86 / 3.22 / 7.21 | 1 |
| #919 | medium | F (F, F) | 4 / 31 / 97.0 | 1.29 / 6.16 / 37.20 | 3 |
| #942 | medium | F (C*, F) | 17 / 22 / 62.7 | 2.40 / 4.49 / 41.75 | 3 |

\* Judge 1 picked C only because 3 of F's test suites were red, and said F wins if they were test-only
fixes. They were (fixture bugs, fixed in the port). F's active minutes exclude time parked waiting on the
human (0.4 / 230 / 85 / 616 min), at the user's direction.

## Where flow3's time and money go

Stage time excludes parked time. Build = spec tests + implement.

| Ticket | Rounds | Plan | Build | Review | Fix |
|---|---|---|---|---|---|
| #955 | 1 | 3.3 min / $1.87 | 1.0 / $0.15 | 19.8 / $0.74 | 0.2 / $0.04 |
| #921 | 1 | 8.6 / $5.33 | 2.5 / $0.17 | 2.8 / $1.21 | 5.3 / $0.50 |
| #919 | 3 | 28.0 / $14.42 | 9.2 / $1.08 | 22.0 / $19.57 | 37.5 / $2.13 |
| #942 | 3 | 13.9 / $16.68 | 12.5 / $2.24 | 22.8 / $21.16 | 13.1 / $1.67 |

- Writing the code is cheap in every run ($0.15-2.24).
- The medium tickets cost more because they ran **3 review rounds instead of 1** (about $20 of review each)
  and **planning cost $14-17** (two plan parks each). Together those are about 85% of F's spend on the mediums.
- The plan stage is where the human decisions surfaced. The review rounds are where the correctness
  catches came from (#942's active-time error, which C and H both shipped).

## Why flow3 won the mediums

- **#919 (temp-folder sweep).** Only F did what the human settled through cards: protect folders still in
  use, give an unmarked folder an expiring placeholder, and apply the strict rule. C and H deleted unmarked
  folders after 10 minutes, and a probe showed both deleting a folder under a live child process. The
  original ticket did not settle those questions. The answers came out of planning.
- **#942 (ticket costs).** Two reasons. Correctness: C and H reported 8.5 h active for a driver that had
  been dead for 8 h (F: 0.67 h), showed checks with no timing as 0 s, and printed `+0/-0` rows. That is
  the original ticket's "active hours" done wrong, regardless of any decision. Decisions: F met all 7 owner
  decisions; C and H met none fully.

So, to the question "is the win that the ticket did not capture everything, and the gaps only showed up
during the work?": **mostly yes for #919, half yes for #942.** On #942, review also caught a real
correctness bug that the decisions did not cover.

### The confound

C and H were built from plans written from the original ticket, before the human answered any card.
F planned itself and got the answers. The comparison therefore mixes two things:

- (a) having the human's decisions, and
- (b) flow3's process (multi-round review, spec tests).

This round cannot separate them. The evidence fits "the human's decisions and the small pivots during
grooming are where the human matters", but it does not prove it.

**Clean test (proposed for round 1b):** on the next medium ticket, run C from the final, answered plan
(flow3's decisions file folded into the plan) and compare it with F. Then:

- If C matches F, the value is the grooming, and a cheap "groom, then cowboy" path wins.
- If F still wins, the review rounds are earning their $20.

## Hypotheses

- **H1 (small tickets default to C): CONFIRMED.** C passed every gate, the judges preferred it on both,
  and it cost 27% of the cheaper other arm. Its ports were small: a test case, and doc wording.
- **H2 (H's rounds catch what C misses on mediums): REJECTED.** H beat C on 0 of 2. On #942 both shipped
  the same active-time error, and on #919 both shipped the same deletion behaviour. Under the rule,
  mediums do not go to H. They go to C or F (see the confound above).
- **H3 (H/F add >= 3x test lines with no extra catches): PARTLY.** F's test volume was 3x+ C's on all four
  (#942: 1131 vs 197 lines; #955 and #921 had 134- and 258-line test files for fixes of about 35 lines;
  #919 about 2.5k lines in total, with slow suites). H's was not. On the mediums, F's tests came with
  real catches, so the "no extra catches" half holds only on the smalls. Action: cap generated tests on
  small tickets (feeds the test-control work). Do not cap review on mediums yet.
- **H4 (flow3 asks <= 2 human cards, none mechanical): FAILED.** Needless stops:
  - a plan-split card twice (C built the same scope in one commit);
  - duplicate cards (3 cards for 1 decision on #942, 2 for 1 on #919);
  - re-asks in round 2 of decisions already answered (r2-9, r2-1);
  - a low-stakes card about seconds of interpreter time.
  Also: the merge gate said "tests passed" after running only 1 of 4 touched suites, and the
  "decided before" history labels Claude's answers as the human's.
- **H7 (human minutes): C < H < F.**
  - C and H needed only the plan and the judging.
  - F's cards were 7 human on #942, 6 on #919, 1-2 on the smalls.
  - flow3's wall time is dominated by waiting on the human (616 min on #942). That time is the human's
    schedule, not flow3's speed, and it is excluded from the comparison above.

## Decisions this supports

1. Small, clear tickets go to `/cowboy-coder`. Stop routing them through flow3 or `/implement-with-haiku`.
2. Retire H (headless `/implement-with-haiku`) as a builder candidate. It lost on cost, time and catches.
3. Medium tickets with open questions: keep flow3 for now, pending round 1b (groomed plan, then cowboy).
4. File flow3 tickets for the H4 stops and the gate that ran only one suite.

## Not measured / limits

- n = 4 tickets, two per size. Treat this as direction, not proof.
- F's cost includes the user-approved 2x allowance. Pricing for C and H comes from transcripts.
- Catches were counted from judge findings and probes, not from a fixed reviewer pass.

## Follow-up 2026-12-13: review rounds, decisions, test quality

Raw files: `round1-analysis/` (ab-rounds, survey-a/b, test-quality). "Major" is a Sonnet reader's judgment.

**Rounds.** In 20 random recent flows, r0 found 69 of 138 majors (50%). Later rounds averaged
1.7 (r1), 1.8 (r2) and 2.2 (r3) majors per flow and did not converge to 0. Many later majors were
regressions or incomplete fixes from the round before. Each round costs a flat $5-9, over 90% of it review.
About 60-70% of triage rows are duplicates. The A/B flows show the same: #942 found 6, 2, 0 majors; #919 found 6, 5, 4, mostly fix-break-fix in deletion code.

**Decisions.** There were 418 cards, of which 221 (53%) were needless and 67 were major decisions or pivots.
Pivots cluster on product-behaviour tickets and tickets with open questions left in. Cost tracks units,
lines and rounds, not ticket word count. Only 2 of 20 tickets were judged fully enough to build from.

**Draft size definition** (to be validated):
- Small: at most 3 units. All behaviour is decided in the text. Names the files or functions. No open questions. One module.
- Medium: 4-9 units, or any open product or behaviour choice.
- Large: 10 or more units, or a plan-split card. Split it before building.

**Test quality.** H did not beat C. The two were equal on #921 and #942. On #955, H's test locked in the overflow bug. H was better only on #919 (more edge cases, at 3x the volume). H and C missed the same defects. F's tests caught real things the others missed, at 5-12x the test volume with heavy waste.
