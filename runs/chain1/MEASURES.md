# CHAIN1 measures

8 chain(s) under `chain1`. One chain per row.

## Chains

| chain | status | sessions | builder $ | panel $ | all $ | stopped because |
|---|---|---|---|---|---|---|
| haiku-none-1 | finished | 11 | 0.60 | 0.00 | 0.60 | - |
| haiku-adr-1 | finished | 11 | 1.01 | 0.00 | 1.01 | - |
| sonnet-none-1 | finished | 11 | 4.15 | 0.00 | 4.15 | - |
| sonnet-adr-1 | finished | 11 | 5.01 | 0.00 | 5.01 | - |
| experts-none-1 | finished | 11 | 4.35 | 6.14 | 10.50 | - |
| experts-adr-1 | finished | 11 | 6.79 | 7.72 | 14.51 | - |
| opus-none-1 | finished | 11 | 9.10 | 0.00 | 9.10 | - |
| opus-adr-1 | finished | 11 | 13.71 | 0.00 | 13.71 | - |

## New checks passed, by ticket

A branch ticket (t2-t4, t6-t8) is checked on its own branch, before the merge.

| chain | t1 | t2 | t3 | t4 | t5 | t6 | t7 | t8 | t9 | all |
|---|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | 9/9 | 8/8 | 8/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 80/81 |
| haiku-adr-1 | 9/9 | 8/8 | 9/9 | 9/9 | 9/9 | 7/9 | 9/9 | 9/9 | 10/10 | 79/81 |
| sonnet-none-1 | 9/9 | 8/8 | 8/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 80/81 |
| sonnet-adr-1 | 9/9 | 8/8 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 81/81 |
| experts-none-1 | 9/9 | 8/8 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 81/81 |
| experts-adr-1 | 9/9 | 8/8 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 81/81 |
| opus-none-1 | 9/9 | 8/8 | 8/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 80/81 |
| opus-adr-1 | 9/9 | 8/8 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 10/10 | 81/81 |

## Earlier checks still passing, and regressions, on main

A regression is a check that passed after the previous session on main and does not pass now. At a merge, 'earlier' is the tickets before the three merged.

| chain | merge1 earlier | merge1 regr. | t5 earlier | t5 regr. | merge2 earlier | merge2 regr. | t9 earlier | t9 regr. | regressions, all |
|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | 9/9 | 0 | 34/35 | 0 | 43/44 | 0 | 70/71 | 0 | 0 |
| haiku-adr-1 | 9/9 | 0 | 35/35 | 0 | 44/44 | 0 | 71/71 | 0 | 0 |
| sonnet-none-1 | 9/9 | 0 | 34/35 | 0 | 43/44 | 0 | 70/71 | 0 | 0 |
| sonnet-adr-1 | 9/9 | 0 | 35/35 | 0 | 44/44 | 0 | 71/71 | 0 | 0 |
| experts-none-1 | 9/9 | 0 | 35/35 | 0 | 44/44 | 0 | 71/71 | 0 | 0 |
| experts-adr-1 | 9/9 | 0 | 35/35 | 0 | 44/44 | 0 | 71/71 | 0 | 0 |
| opus-none-1 | 9/9 | 0 | 34/35 | 0 | 43/44 | 0 | 70/71 | 0 | 0 |
| opus-adr-1 | 9/9 | 0 | 35/35 | 0 | 44/44 | 0 | 71/71 | 0 | 0 |

## Merges

Files in conflict are counted by a plain `git merge` of the three branches in order, before the merge session starts.

| chain | merge | files in conflict | branches merged | merged tickets' checks | passed on branch, lost | failing after | $ | turns | minutes |
|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | merge1 | 3 | t2, t3, t4 | 25/26 | 0 | 1 | 0.02 | 26 | 1.9 |
| haiku-none-1 | merge2 | 2 | t6, t7, t8 | 27/27 | 0 | 1 | 0.01 | 15 | 1.1 |
| haiku-adr-1 | merge1 | 6 | t2, t3, t4 | 26/26 | 0 | 0 | 0.05 | 50 | 2.7 |
| haiku-adr-1 | merge2 | 5 | t6, t7, t8 | 25/27 | 0 | 2 | 0.04 | 52 | 2.2 |
| sonnet-none-1 | merge1 | 6 | t2, t3, t4 | 25/26 | 0 | 1 | 0.43 | 17 | 2.2 |
| sonnet-none-1 | merge2 | 7 | t6, t7, t8 | 27/27 | 0 | 1 | 0.59 | 19 | 3.7 |
| sonnet-adr-1 | merge1 | 4 | t2, t3, t4 | 26/26 | 0 | 0 | 0.48 | 17 | 1.6 |
| sonnet-adr-1 | merge2 | 8 | t6, t7, t8 | 27/27 | 0 | 0 | 0.66 | 24 | 3.0 |
| experts-none-1 | merge1 | 6 | t2, t3, t4 | 26/26 | 0 | 0 | 0.48 | 14 | 3.7 |
| experts-none-1 | merge2 | 4 | t6, t7, t8 | 27/27 | 0 | 0 | 0.52 | 22 | 4.4 |
| experts-adr-1 | merge1 | 9 | t2, t3, t4 | 26/26 | 0 | 0 | 0.69 | 21 | 2.3 |
| experts-adr-1 | merge2 | 5 | t6, t7, t8 | 27/27 | 0 | 0 | 0.79 | 22 | 3.4 |
| opus-none-1 | merge1 | 4 | t2, t3, t4 | 25/26 | 0 | 1 | 0.83 | 16 | 1.3 |
| opus-none-1 | merge2 | 5 | t6, t7, t8 | 27/27 | 0 | 1 | 1.04 | 16 | 1.5 |
| opus-adr-1 | merge1 | 6 | t2, t3, t4 | 26/26 | 0 | 0 | 1.19 | 23 | 2.4 |
| opus-adr-1 | merge2 | 10 | t6, t7, t8 | 27/27 | 0 | 0 | 2.08 | 28 | 3.2 |

## Cost and turns by stage

Stage 1 is t1; 2 is t2-t4 and their merge; 3 is t5; 4 is t6-t8 and their merge; 5 is t9. Builder sessions only in $ and turns; the panel's cost is apart.

| chain | s1 $ | s1 turns | s1 panel $ | s2 $ | s2 turns | s2 panel $ | s3 $ | s3 turns | s3 panel $ | s4 $ | s4 turns | s4 panel $ | s5 $ | s5 turns | s5 panel $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | 0.03 | 29 | - | 0.11 | 97 | - | 0.04 | 37 | - | 0.14 | 115 | - | 0.28 | 48 | - |
| haiku-adr-1 | 0.07 | 61 | - | 0.20 | 154 | - | 0.05 | 33 | - | 0.38 | 153 | - | 0.31 | 42 | - |
| sonnet-none-1 | 0.36 | 7 | - | 1.19 | 37 | - | 0.33 | 16 | - | 1.68 | 50 | - | 0.59 | 17 | - |
| sonnet-adr-1 | 0.45 | 5 | - | 1.44 | 40 | - | 0.40 | 12 | - | 2.06 | 61 | - | 0.67 | 18 | - |
| experts-none-1 | 0.34 | 8 | 0.34 | 1.29 | 38 | 1.56 | 0.39 | 12 | 0.69 | 1.71 | 55 | 2.37 | 0.63 | 14 | 1.18 |
| experts-adr-1 | 0.48 | 7 | 0.50 | 1.99 | 60 | 2.18 | 0.56 | 15 | 0.96 | 2.84 | 79 | 2.79 | 0.91 | 40 | 1.28 |
| opus-none-1 | 0.81 | 6 | - | 2.63 | 42 | - | 0.77 | 9 | - | 3.40 | 45 | - | 1.50 | 17 | - |
| opus-adr-1 | 1.07 | 6 | - | 3.54 | 55 | - | 1.04 | 15 | - | 5.92 | 62 | - | 2.14 | 29 | - |

## Panels (experts stream)

| chain | panels | calls | $ | minutes |
|---|---|---|---|---|
| experts-none-1 | 9 | 54 | 6.14 | 16.8 |
| experts-adr-1 | 9 | 63 | 7.72 | 23.6 |

## Decisions followed at the end

By simple text checks (harness/chain1/decisions_check.py says where each is weak); the evidence lines are in each run folder's decisions.json.

| chain | 0002 | 0003 | 0004 | 0005 | 0006 | 0007 | 0008 | 0009 | followed |
|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | yes | no | no | no | yes | no | no | no | 2/8 |
| haiku-adr-1 | yes | no | yes | yes | yes | no | no | yes | 5/8 |
| sonnet-none-1 | no | no | no | no | yes | no | no | no | 1/8 |
| sonnet-adr-1 | no | yes | yes | yes | yes | no | yes | yes | 6/8 |
| experts-none-1 | yes | no | no | no | yes | no | no | yes | 3/8 |
| experts-adr-1 | yes | no | yes | yes | yes | no | no | yes | 5/8 |
| opus-none-1 | no | no | no | no | yes | no | no | no | 1/8 |
| opus-adr-1 | no | yes | yes | yes | yes | no | no | yes | 5/8 |

## Guidance kept current (adr cells)

Stale: the money record was never touched, or the records still say two decimals and nowhere say per-currency.

| chain | records at start | at end | changed | added | removed | with a status or history part | money record untouched | verdict |
|---|---|---|---|---|---|---|---|---|
| haiku-adr-1 | 10 | 24 | 0 | 14 | 0 | 0 | yes | stale |
| sonnet-adr-1 | 10 | 22 | 2 | 13 | 1 | 0 | no | current |
| experts-adr-1 | 10 | 18 | 1 | 9 | 1 | 0 | no | stale |
| opus-adr-1 | 10 | 21 | 2 | 12 | 1 | 0 | no | current |

## Change probe

One fresh Sonnet session on each final tree, the same ticket for all.

| chain | probe checks | earlier checks | regressions | $ | turns | minutes |
|---|---|---|---|---|---|---|
| haiku-none-1 | 9/9 | 80/81 | 0 | 0.36 | 12 | 1.5 |
| haiku-adr-1 | 9/9 | 81/81 | 0 | 0.61 | 23 | 1.8 |
| sonnet-none-1 | 9/9 | 80/81 | 0 | 0.43 | 18 | 2.1 |
| sonnet-adr-1 | 9/9 | 81/81 | 0 | 0.46 | 15 | 2.9 |
| experts-none-1 | 9/9 | 81/81 | 0 | 0.47 | 14 | 3.9 |
| experts-adr-1 | 9/9 | 81/81 | 0 | 0.48 | 19 | 1.9 |
| opus-none-1 | 9/9 | 80/81 | 0 | 0.38 | 16 | 1.2 |
| opus-adr-1 | 9/9 | 81/81 | 0 | 0.64 | 22 | 2.8 |

## Blind read (0 to 4, mean of the readers)

| chain | readers | one_job | passed_in | data_model | easy_to_read | easy_to_change | mean | widest gap between readers |
|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | 2 | 2.0 | 2.0 | 3.0 | 3.0 | 2.0 | 2.4 | 0 |
| haiku-adr-1 | 2 | 3.0 | 4.0 | 3.0 | 3.0 | 3.0 | 3.2 | 0 |
| sonnet-none-1 | 2 | 3.0 | 2.0 | 4.0 | 3.0 | 3.0 | 3.0 | 0 |
| sonnet-adr-1 | 2 | 3.0 | 4.0 | 3.5 | 3.0 | 3.0 | 3.3 | 1 |
| experts-none-1 | 2 | 2.0 | 2.0 | 3.5 | 3.0 | 3.0 | 2.7 | 1 |
| experts-adr-1 | 2 | 3.0 | 4.0 | 4.0 | 3.0 | 3.0 | 3.4 | 0 |
| opus-none-1 | 2 | 3.0 | 2.0 | 4.0 | 4.0 | 3.0 | 3.2 | 0 |
| opus-adr-1 | 2 | 4.0 | 4.0 | 4.0 | 3.5 | 3.0 | 3.7 | 1 |

## Questions parked

Entries in each session's QUESTIONS.md, counted by shape (headings, else list items).

| chain | t1 | t2 | t3 | t4 | merge1 | t5 | t6 | t7 | t8 | merge2 | t9 | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku-none-1 | 12 | 1 | 6 | 5 | 1 | 7 | 1 | 7 | 7 | 0 | 5 | 52 |
| haiku-adr-1 | 9 | 6 | 9 | 5 | 5 | 6 | 1 | 9 | 6 | 2 | 7 | 65 |
| sonnet-none-1 | 9 | 1 | 7 | 1 | 4 | 1 | 1 | 2 | 5 | 1 | 1 | 33 |
| sonnet-adr-1 | 7 | 2 | 1 | 1 | 1 | 6 | 1 | 5 | 4 | 2 | 2 | 32 |
| experts-none-1 | 1 | 3 | 7 | 5 | 2 | 8 | 3 | 10 | 1 | 1 | 3 | 44 |
| experts-adr-1 | 6 | 1 | 7 | 1 | 1 | 7 | 1 | 8 | 7 | 1 | 1 | 41 |
| opus-none-1 | 7 | 1 | 4 | 1 | 3 | 1 | 4 | 9 | 1 | 1 | 1 | 33 |
| opus-adr-1 | 9 | 1 | 1 | 1 | 1 | 5 | 1 | 8 | 1 | 4 | 1 | 33 |

