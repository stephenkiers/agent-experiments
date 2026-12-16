# Every card flow3 raised in the paired runs, and who answered it

A card is a question flow3 parks for a person. "Human" means the owner answered it. "Claude" means the
orchestrating session answered it under the protocol rule that Claude answers only mechanical cards.
C and H raised no cards in any pair: C has no channel to ask, and H was told to take the recommended
option wherever it would have asked.

Source: the private `cards.log` and `ab.jsonl`. Round 0 and 1 rows are from the public claude-helpers
repo and keep their card ids. Round 2 rows are from private app A, renumbered A-1 to A-6, with the
product detail removed.

## Round 0 (pilot): claude-helpers #1053

| Card | Stage | Answered by | Answer | Note |
|---|---|---|---|---|
| match-source | plan | human | carl-groups, with 2 free-text conditions | Waited about 25 minutes for the owner. The 2 conditions were dropped by flow3 (defect) and re-sent with `flow3 say`. |
| 8 beyond-ticket scope cards | plan | human | 7 file_it, 1 leave | |
| r0-44 | review | human | fix | Judgment card. |
| r0-22, r0-25 | review | Claude | tighten test | Test-tightening cards; should not have been asked (H4). |
| r1-11 | review round 1 | Claude | add tests | |

## Round 1: claude-helpers builder trios

| Ticket | Card | Answered by | Answer | Note |
|---|---|---|---|---|
| #955 | plan-confirm "nothing needed your answer" | Claude | continue | Mechanical card; an H4 violation by itself. |
| #921 | snapshot-scope | human | rebase-only | |
| #921 | timeout-coverage | human | document-gap | |
| #921 | r0-15 | human | leave | Low-impact wording card. Parked about 3 hours unseen. |
| #921 | s5-reason | Claude | update-test | Mechanical: flow3's own spec test against its own fix. |
| #919 | legacy-unmarked | human | age, with direction (report leftovers, 7 days, at most 10) | |
| #919 | child-liveness | human | record | |
| #919 | orphan-action | human | stop-after-timeout | |
| #919 | beyond-unwind-kill | human | fix | |
| #919 | plan-split | human | continue | 7 units over the split limit of 5. C and H built it as one ticket. |
| #919 | r0-32 and r0-9 | human | expire (both) | One decision asked on two cards; the duplicate merge (#1053's feature) missed it. |
| #919 | r1-33 | human | warn_only | |
| #919 | r1-6 | human | fix | |
| #919 | r2-9 | Claude | fix | Restated the owner's r1-6 answer; a re-ask. |
| #942 | stopped-time | human | by_class | |
| #942 | abandoned-attempts | human | include | |
| #942 | active-hours | human | elapsed, with direction: waiting on a person never counts as active; report active, waiting and idle apart | |
| #942 | small-definition | human | light-path | |
| #942 | beyond-code-head | human | fix | |
| #942 | beyond-plan-spend | human | fix | |
| #942 | plan-split | human | continue | Second plan-split card in the A/B. C built the ticket in one 484-line commit. |
| #942 | r0-2 | human | leave | Low-stakes card about seconds of interpreter time. |
| #942 | r1-19, r1-5, r1-25 | Claude | fix | Three cards for one decision the owner's direction already settled. |
| #942 | r2-1 | Claude | fix | Round-2 re-ask of the r1-19 decision. |

`ab.jsonl` records #921 as 2 human cards and #942 as 7 human and 5 Claude cards; the lines above are
from `cards.log`, which logs each answer. The difference is one card in each ticket: the #921 review card
answered after the builder row was written, and how the #942 plan-split answer was counted.

## Round 2: private app A

| Ticket | Cards (human) | Cards (Claude) | Notes |
|---|---|---|---|
| A-1 | r2-13 (leave, after a read-only data check found 0 of 37 stored records affected); r3-2 and r3-11 (fix); r3-5 (fix) | r3-3 (a fact: 37 rows) | After the four "fix" answers flow3 went straight to the gate with no fix round, and the gate listed them as "you answered fix, and it was not done" while saying ready (defect). |
| A-2 | plan-split (split) | | Raised because the plan had 7 units, over the limit of 5. |
| A-3 | 11 plan cards, 3 of them restating rulings already recorded; plan-split again on the child (continue); r0-1, r0-6, r0-23 (fix); r1-19 (keep, add a comment); one behaviour card (option A) | 5 review cards relayed as fix, following a plan ruling | Recursive split prompt (defect). |
| A-4 | plan-split again (split into A-5 and A-6) | | |
| A-5 | 4 plan cards (keep docs in A-6; refuse; refuse again; fix); plan-split (continue as one, to stop the loop); 3 test-edit cards that weakened tests (change, keep strict) | 2 factual cards after the second send-back; 1 retry | flow3 offered only "apply loosely" or "keep and stall" on the test-edit cards. |
| A-6 | 3 plan cards (doc-shipped; fix; fix). C's docs never got these rulings. | 1 (document, restating the owner's answer) | flow3 read "fix it in this ticket" as a code fix and re-asked, then stopped at the 2-question-round cap (defect). |

Counting is rougher in round 2 than in round 1 because some answers were given in batches through a
dashboard. Read the round 2 counts as "many, and several were repeats", not as exact.
