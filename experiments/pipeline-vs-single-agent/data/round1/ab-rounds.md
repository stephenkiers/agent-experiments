# flow3 review rounds: effectiveness (#955, #921, #919, #942)

Method. Read from recorded facts: steps/05-review.md (findings, severity, verdicts, triage buckets, cards), steps/06-fix.md (given/fixed/left open), decisions/*.json (cards and who answered), events.jsonl (call cost_usd, stage_start/stage_end). Round cost = every `call` event in that round's review stage (including its re-entry after a park, which holds card_matcher) plus that round's fix stage. Minutes = sum of stage_start..stage_end for review and fix; parked time is outside those intervals. Excludes plan, implement, ship and merge costs. "Major" is MY classification from finding titles and detail text (not from code inspection) using the brief's definition; reviewer severity labels were not used as the test. Duplicate counts are approximate (triage rows saying "Duplicate of"/"Same as"). Every major below is inference-from-text unless noted.

## Summary table

| Flow | Round | Raw findings (confirmed/refuted) | Triage rows (dup) | Asked human (cards) | MAJOR | Major fixed | Round cost | Review+fix min | Cost per major |
|---|---|---|---|---|---|---|---|---|---|
| 955 | 0 | 3 (1/2) | 1 (0) | 0 (0) | 0 | 0 | $0.78 | 19.8+0.2 (15 min of that is an unexplained idle gap) | n/a |
| 921 | 0 | 15 (7/8) | 6 (1) | 1 (2 incl. one raised in fix) | 0 | 0 | $1.71 | 2.8+5.3 | n/a |
| 919 | 0 | 50 (47/3) | 44 (27) | 3 (2) | 6 | 6 | $7.74 | 8.1+10.7 | $1.29 |
| 919 | 1 | 32 (29/3) | 28 (16) | 2 (2) | 5 | 4 (1 deferred by human) | $7.01 | 7.4+13.6 | $1.40 |
| 919 | 2 | 35 (32/3) | 32 (19) | 1 (1) | 4 | 4 | $6.96 | 6.5+13.2 | $1.74 |
| 942 | 0 | 39 (36/3) | 35 (23) | 1 (1) | 6 | 5 (1 partial) | $9.33 | 8.4+7.0 | $1.56 |
| 942 | 1 | 32 (29/3) | 29 (19) | 4 (3) | 2 | 2 | $7.84 | 7.6+3.3 | $3.92 |
| 942 | 2 | 8 (7/1) | 7 (0) | 1 (1) | 0 | 0 | $5.66 | 6.7+2.8 | none |

Flow totals (all calls): 955 $2.80, 921 $7.21, 919 $37.20, 942 $41.75. Review+fix of rounds is 80-100 percent of 919/942 cost. Review is 90+ percent of each round's cost; fix is $0.4-0.9.

## Per flow detail

### #955 (1 round, light path, 145 changed lines)
- Round 0: 3 findings. r0-3 confirmed (error text says "positive integer" but 1000000000 is rejected; fixed by an extra stderr line). r0-1, r0-2 refuted. 0 major. No cards. No later round to catch regressions.
- Cost $0.78 (review $0.74, fix $0.04). Review stage shows 19.8 min but 22:08:13 to 22:23:13 has no event between the Carl call and the verifier call; real work about 5 min (inference: machine or queue stall, not recorded).

### #921 (1 round, light path, 217 changed lines)
- Round 0: 15 findings, 7 confirmed, 8 refuted (6 of the refuted were medium and mostly the same SHA-256/40-hex point, which Carl correctly said is a repo-wide convention). Fixed: r0-1 missing test for new skip path, r0-2/r0-6 comment placement, r0-3 test docstrings, r0-4 accept 64-hex ids, r0-5 wrap rev-parse so a missing ref is reported as "base unresolvable". Asked: r0-15 (success reason says "rebased onto origin/<base>"; human: keep). 0 major (r0-5 and r0-4 change a skip message and accept SHA-256; I rate them low).
- Cards: r0-15 real decision. s5-reason raised inside fix because the fix agent may not edit protected test S5; real choice but caused by test protection, not a review finding.
- Bookkeeping fact: the fix ledger ends with r0-5 "Left open" although commit a2-1 states it fixed; ship fast check passed.
- Cost $1.71, 8.1 min.

### #919 (3 rounds, medium)
Round 0 (50 raw findings, 3 high; about 17 distinct roots, 27 duplicate rows). 44 triaged as doing-it, 3 asked, 0 refuted lost. Majors, all fixed:
1. Sweep deletes a user's directory when a registered worktree's parent has a flow3-style name (r0-7 plus 9 dups; 10 reviewers found it).
2. _forget_missing reports "removed" when deregistration failed (r0-41).
3. Incomplete command record counted idle, folder deleted under live command (r0-10).
4. Identity checked once, not just before each kill (r0-8).
5. Command started but unrecorded can have its worktree deleted (r0-32/r0-16/r0-9; human chose expiring placeholder).
6. Merge path sweep between head check and clone (r0-51).
Cards: 2 (r0-32/r0-16 real; r0-9 same decision, answered in the same reply = duplicate).

Round 1 (32 raw, about 12 roots, 16 dup rows). Majors:
1. Fail-closed deregistration blocks cleanup for good when repo_root is not a git repo (r1-10 plus 8 dups). REGRESSION from round 0 fix r0-41. Fixed.
2. Setup probe grabs the new folder's lock and crashes scratch_dir (r1-25 plus 5 dups). REGRESSION from round 0 fix r0-52. Fixed.
3. pgid not enforced equal to pid, signal can go to a different group than verified (r1-8). Fixed.
4. A user worktree can still match the layout and be removed, and the same folder was still deletable via the listdir path (r1-6, r1-13). Fixed; r1-6 asked the human (keep and warn on locked or dirty).
5. Shell leader exiting on TERM leaves children alive and unkilled (r1-33). Human: keep strict rule, add remedy text and test. Behaviour unchanged, so counted as found but not fixed.
Cards: r1-6, r1-33, both real decisions. Fix ledger lists r1-6 and r1-19 left open; round 2 review shows the outside-root guard in place (inference: ledger stale).

Round 2 (35 raw, about 13 roots, 19 dup rows). Majors (all fixed in the unreviewed last fix):
1. `rejected` pop also drops dead owner-marked flow3 folders, so they are never cleaned: defeats the ticket's goal (r2-2/r2-10 and 5 dups). REGRESSION from r1-13 fix.
2. Dirty-worktree check obeys status.showUntrackedFiles, so a worktree with untracked work can be deleted (r2-5/21/25 and 3 dups). REGRESSION from the human-chosen r1-6 fix.
3. _setup_state treats a failed lock open as "free" (r2-1 and 5 dups). From the r1-2 fix.
4. A nested user worktree under a prefix-named temp folder is still force-removed (r2-35). Incomplete round 1 fix.
Card: r2-9 (keep aged folders outside the temp root forever vs the 7-day rule). It is the consequence of the human's own r1-6 answer. Human: keep protection and document. A decision, but follow-on rather than new.

### #942 (3 rounds, medium)
Round 0 (39 raw, 8 high, about 12 roots, 23 dup rows; the --since bug was reported 7 times, the merged-elsewhere gap 9 times). Majors:
1. --since accepts unpadded date, then string-compares and drops tickets silently (r0-1). Fixed.
2. Refused resume after a dead driver turns dead time into active time (r0-3, 6 dups). Fixed.
3. merged-elsewhere on a dead-driver flow counts dead gap as active (r0-4, 9 dups). Fixed.
4. Rate-limit sleeps counted as active (r0-9). Only the heal-event half fixed; triage's own gut check says the shared back-off remainder stays. Partial.
5. Code/test split uses this repo's testctl rule on every repo (r0-15). Fixed.
6. Older merge line count beats newer ship count (r0-29, low severity, marginal major). Fixed.
Card: r0-2 (count reply-interpretation seconds as active?). Real; left as is and documented.

Round 1 (32 raw, 1 high, about 10 roots, 19 dup rows; 11 findings were one docs/docstring mismatch created by the r0-29 fix, 6 were the duplicated predicate). Majors:
1. Shared back-off sleep still counted as active (r1-19, r1-5, r1-25, r1-27). Fixed via new limit_wait event. This is the part of r0-9 that round 0 triage left open.
2. One parallel call's limit sleep marks siblings' working time idle (r1-18 plus 4). REGRESSION from the round 0 r0-9 fix. Fixed.
Cards: 3 cards for one decision. r1-19 real; r1-5 and r1-25 literally "Same decision as r1-19" (re-asks, one human reply answered all). Fix agent was blocked twice on out-of-list files (runner.py, test file) and retried on sonnet.

Round 2 (8 raw, 0 high, 7 roots, 0 dups). No major. Items: no test for the limit_wait event, carried-forward dead-driver event loses its stage in the journal line (low, introduced by r1-21 fix), blank line, quote style, docs wording, plus card r2-1 asking whether to formalise limit_wait in the agreed events list. r2-1 is a near re-ask: the human chose that event in round 1. It stayed "left open" in the fix ledger because the plan file is outside the editable files.

## Answers

Did rounds 2 and 3 (the second and third review rounds, r1 and r2 in id terms) find anything major?
- #942: round 1 yes (2 majors, one a regression from round 0, one the unfinished half of a round 0 finding); round 2 no, it was cleanup of round 1's fixes plus one near re-ask card. So the second round earned its cost, the third did not.
- #919: yes in every round (5 then 4 majors), and 6 of the 9 majors in rounds 1-2 are regressions or incomplete fixes of the previous round's changes (r1: 2 of 5 regressions; r2: 3 of 4 regressions, 1 incomplete). Round 2's own fixes were never re-reviewed, so the same cascade may continue. So #919 shows no diminishing returns in count, but a loop of fix-breaks-guard-fix. Severity labels are mostly low/medium in later rounds; the issues are in delete-safety code where a low is still data loss.
- Churn: 60 to 70 percent of triage rows in the medium flows are duplicates of a root already listed (919: 27/44, 16/28, 19/32; 942: 23/35, 19/29). Duplicates cost reviewer calls but not fix cost, since one fix covers the group. Cards were mostly real decisions, except 942 round 1 (2 of 3 cards re-asks), 942 round 2 (near re-ask), 919 round 0 (1 of 2 duplicate), 919 round 2 (follow-on to the human's own answer).

Cost per major (round review+fix cost divided by majors):
- #919: $1.29, $1.40 (or $1.75 per major actually fixed), $1.74.
- #942: $1.56, $3.92, infinite (0 major, $5.66).
- Small flows: 0 major each at $0.78 and $1.71, which suggests the light path found nothing major; that cannot show the review would have missed one.
- Costs are nearly constant per round (about $5-8) because the review cost is dominated by 17-20 reviewer calls regardless of diff size; the later rounds of #942 reviewed a tiny delta at near full price (round 2: 34 calls for 8 findings).

Where were major fixes found? #942: 6 of 8 in round 0, 2 in round 1, 0 in round 2 (75 percent / 25 percent / 0). #919: 6 of 15 in round 0, 5 in round 1, 4 in round 2 (40 / 33 / 27 percent), but 5 of the later 9 were introduced by the previous round's fixes.

Caveats. Major classification is by title/detail text, so borderline cases were listed in the JSON notes (e.g. #919 doctor report loss, r2-6). The review stage in #955 includes an unexplained 15-minute gap. Fix cost for a round is the cost of fixing that round's findings. Findings from the final round's fix were never re-reviewed. Plan, implement and ship costs are excluded, and only 4 flows were sampled.
