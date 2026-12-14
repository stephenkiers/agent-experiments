# Overnight run: status

Spent $114.76 of the $120 cap.

- 01:59 started at commit 297359c902; first run number 0003; cap $75, spent $5.97
- 02:00 done stage 1 one strict r1: {"complete": true, "surfaced_top20": 13, "surfaced_all": 17, "questions": 29, "cost_usd": 0.3652}
- 02:00 done stage 1 one strict r2: {"complete": true, "surfaced_top20": 14, "surfaced_all": 21, "questions": 32, "cost_usd": 0.4631}
- 02:00 done stage 1 one strict r3: {"complete": true, "surfaced_top20": 13, "surfaced_all": 20, "questions": 36, "cost_usd": 0.4122}
- 02:01 done stage 1 checklist strict r1: {"complete": true, "surfaced_top20": 15, "surfaced_all": 20, "questions": 37, "cost_usd": 0.4055}
- 02:02 done stage 1 checklist strict r2: {"complete": true, "surfaced_top20": 14, "surfaced_all": 20, "questions": 38, "cost_usd": 0.4405}
- 02:02 done stage 1 checklist strict r3: {"complete": true, "surfaced_top20": 15, "surfaced_all": 17, "questions": 33, "cost_usd": 0.3728}
- 02:05 done stage 1 five strict r1: {"complete": true, "surfaced_top20": 13, "surfaced_all": 24, "questions": 54, "cost_usd": 0.7954}
- 02:05 done stage 1 five strict r2: {"complete": true, "surfaced_top20": 14, "surfaced_all": 23, "questions": 51, "cost_usd": 0.789}
- 02:06 done stage 1 five strict r3: {"complete": true, "surfaced_top20": 13, "surfaced_all": 22, "questions": 47, "cost_usd": 0.7903}
- 02:09 done stage 1 panel strict r1: {"complete": true, "surfaced_top20": 14, "surfaced_all": 29, "questions": 55, "cost_usd": 0.8168}
- 02:09 done stage 1 panel strict r2: {"complete": true, "surfaced_top20": 14, "surfaced_all": 27, "questions": 55, "cost_usd": 0.8064}
- 02:09 done stage 1 panel strict r3: {"complete": true, "surfaced_top20": 11, "surfaced_all": 25, "questions": 55, "cost_usd": 0.8186}
- 02:09 GATE 6 (one asker surfaces at most 65% of 39 = 25.35): runs [17, 21, 20]: passed
- 02:13 done build floor r1: {"complete": true, "matched_non_default": 11, "matched_default": 5, "questions": 0, "cost_usd": 0.6367}
- 02:14 done build floor r2: {"complete": true, "matched_non_default": 10, "matched_default": 5, "questions": 0, "cost_usd": 0.6789}
- 02:14 done build floor r3: {"complete": true, "matched_non_default": 11, "matched_default": 5, "questions": 0, "cost_usd": 0.7241}
- 02:21 done build ceiling r1: {"complete": true, "matched_non_default": 39, "matched_default": 6, "questions": 0, "cost_usd": 1.128}
- 02:21 done build ceiling r2: {"complete": true, "matched_non_default": 39, "matched_default": 6, "questions": 0, "cost_usd": 1.0588}
- 02:22 done build ceiling r3: {"complete": true, "matched_non_default": 39, "matched_default": 6, "questions": 0, "cost_usd": 1.167}
- 02:22 GATE 3 (ceiling matches at least 90% of 45): [45, 45, 45]: passed
- 02:22 GATE 4 (floor matches at most 60% of 39): [11, 10, 11]: passed
- 02:22 GATE 5 (every default matched in every floor and ceiling build): [5, 5, 5, 6, 6, 6]: FAILED
- 02:22 A gate failed, so no arm builds were made. Nothing was retuned. Stage 1 continues: it does not depend on the build gates.
- 02:23 done stage 1 one lenient r1: {"complete": true, "surfaced_top20": 14, "surfaced_all": 20, "questions": 29, "cost_usd": 0.4851}
- 02:23 done stage 1 one lenient r2: {"complete": true, "surfaced_top20": 13, "surfaced_all": 14, "questions": 27, "cost_usd": 0.4163}
- 02:23 done stage 1 one lenient r3: {"complete": true, "surfaced_top20": 14, "surfaced_all": 18, "questions": 31, "cost_usd": 0.3756}
- 02:24 done stage 1 checklist lenient r1: {"complete": true, "surfaced_top20": 13, "surfaced_all": 17, "questions": 33, "cost_usd": 0.3793}
- 02:25 done stage 1 checklist lenient r2: {"complete": true, "surfaced_top20": 13, "surfaced_all": 19, "questions": 42, "cost_usd": 0.4423}
- 02:25 done stage 1 checklist lenient r3: {"complete": true, "surfaced_top20": 13, "surfaced_all": 18, "questions": 35, "cost_usd": 0.4119}
- 02:27 done stage 1 five lenient r1: {"complete": true, "surfaced_top20": 14, "surfaced_all": 23, "questions": 50, "cost_usd": 0.7702}
- 02:28 done stage 1 five lenient r2: {"complete": true, "surfaced_top20": 13, "surfaced_all": 24, "questions": 49, "cost_usd": 0.8179}
- 02:28 done stage 1 five lenient r3: {"complete": true, "surfaced_top20": 13, "surfaced_all": 23, "questions": 44, "cost_usd": 0.7545}
- 02:31 done stage 1 panel lenient r1: {"complete": true, "surfaced_top20": 13, "surfaced_all": 27, "questions": 55, "cost_usd": 0.7853}
- 02:32 done stage 1 panel lenient r2: {"complete": true, "surfaced_top20": 19, "surfaced_all": 30, "questions": 53, "cost_usd": 0.8183}
- 02:32 done stage 1 panel lenient r3: {"complete": true, "surfaced_top20": 14, "surfaced_all": 27, "questions": 55, "cost_usd": 0.8367}
- 02:32 finished; spent $25.93. Summary in runs/ch2/SUMMARY.md
- 09:18 second part started at commit 46eada2f74; cap $75, spent $25.93
- 09:18 GATE 3, counted again with D6 as a decision (ceiling matches at least 90% of 45: [45, 45, 45]): passed
- 09:18 GATE 4, counted again with D6 as a decision (floor matches at most 60% of 40: [11, 10, 11]): passed
- 09:18 GATE 5, counted again with D6 as a decision (every one of the 5 defaults matched in every floor and ceiling build: [5, 5, 5, 5, 5, 5]): passed
- 09:18 GATE 6, counted again with D6 as a decision (one asker surfaces at most 65% of 40 = 26.0: [18, 22, 21]): passed
- 09:20 done stage 1 one55 strict r1: {"complete": true, "surfaced_top20": 11, "surfaced_all": 25, "questions": 55, "cost_usd": 0.5586}
- 09:20 done stage 1 one55 strict r2: {"complete": true, "surfaced_top20": 12, "surfaced_all": 25, "questions": 55, "cost_usd": 0.5918}
- 09:20 done stage 1 one55 strict r3: {"complete": true, "surfaced_top20": 15, "surfaced_all": 25, "questions": 55, "cost_usd": 0.537}
- 09:20 stage 1 transcripts used for builds (the middle strict run of each arm): {'one': '0005-s1-one-strict-r3', 'one55': '0035-s1-one55-strict-r2', 'checklist': '0006-s1-checklist-strict-r1', 'five': '0010-s1-five-strict-r2', 'panel': '0013-s1-panel-strict-r2'}
- 09:26 done build one r1: {"complete": true, "matched_non_default": 22, "matched_default": 5, "questions": 36, "cost_usd": 0.9138}
- 09:26 done build one r2: {"complete": true, "matched_non_default": 22, "matched_default": 5, "questions": 36, "cost_usd": 0.8078}
- 09:26 done build one r3: {"complete": true, "matched_non_default": 21, "matched_default": 5, "questions": 36, "cost_usd": 0.7747}
- 09:33 done build panel r1: {"complete": true, "matched_non_default": 27, "matched_default": 5, "questions": 55, "cost_usd": 1.1596}
- 09:33 done build panel r2: {"complete": true, "matched_non_default": 28, "matched_default": 5, "questions": 55, "cost_usd": 1.0031}
- 09:33 done build panel r3: {"complete": true, "matched_non_default": 28, "matched_default": 5, "questions": 55, "cost_usd": 1.032}
- 09:38 done build while r1: {"complete": true, "matched_non_default": 23, "matched_default": 5, "questions": 32, "cost_usd": 1.324}
- 09:40 done build while r2: {"complete": true, "matched_non_default": 23, "matched_default": 5, "questions": 31, "cost_usd": 1.4146}
- 09:40 done build while r3: {"complete": true, "matched_non_default": 22, "matched_default": 5, "questions": 34, "cost_usd": 1.4215}
- 09:46 done build one55 r1: {"complete": true, "matched_non_default": 27, "matched_default": 5, "questions": 55, "cost_usd": 0.8841}
- 09:46 done build one55 r2: {"complete": true, "matched_non_default": 25, "matched_default": 5, "questions": 55, "cost_usd": 0.9228}
- 09:46 done build one55 r3: {"complete": true, "matched_non_default": 26, "matched_default": 5, "questions": 55, "cost_usd": 0.8876}
- 09:52 done build checklist r1: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 37, "cost_usd": 0.8914}
- 09:52 done build checklist r2: {"complete": true, "matched_non_default": 22, "matched_default": 5, "questions": 37, "cost_usd": 0.8975}
- 09:52 done build checklist r3: {"complete": true, "matched_non_default": 25, "matched_default": 5, "questions": 37, "cost_usd": 0.8432}
- 09:57 done build five r1: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 51, "cost_usd": 0.9848}
- 09:57 done build five r2: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 51, "cost_usd": 0.8542}
- 09:58 done build five r3: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 51, "cost_usd": 0.9082}
- 10:00 done stage 1 one55 lenient r1: {"complete": true, "surfaced_top20": 10, "surfaced_all": 23, "questions": 55, "cost_usd": 0.5578}
- 10:00 done stage 1 one55 lenient r2: {"complete": true, "surfaced_top20": 10, "surfaced_all": 25, "questions": 55, "cost_usd": 0.5772}
- 10:00 done stage 1 one55 lenient r3: {"complete": true, "surfaced_top20": 12, "surfaced_all": 27, "questions": 55, "cost_usd": 0.5896}
- 10:00 second part finished; spent $47.27. Summary in runs/ch2/SUMMARY.md
- 10:21 closing-the-gap arms started at commit 59b84a916e; cap $75, spent $47.82
- 10:28 done build std r1: {"complete": true, "matched_non_default": 25, "matched_default": 5, "questions": 36, "cost_usd": 1.2608}
- 10:28 done build std r2: {"complete": true, "matched_non_default": 22, "matched_default": 5, "questions": 36, "cost_usd": 1.1999}
- 10:29 done build std r3: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 36, "cost_usd": 1.343}
- 10:37 done build draft r1: {"complete": true, "matched_non_default": 27, "matched_default": 5, "questions": 77, "cost_usd": 1.3152}
- 10:37 done build draft r2: {"complete": true, "matched_non_default": 26, "matched_default": 5, "questions": 85, "cost_usd": 1.2412}
- 10:37 done build draft r3: {"complete": true, "matched_non_default": 28, "matched_default": 5, "questions": 83, "cost_usd": 1.1799}
- 10:43 done build follow r1: {"complete": true, "matched_non_default": 25, "matched_default": 5, "questions": 44, "cost_usd": 1.1128}
- 10:43 done build follow r2: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 42, "cost_usd": 0.9982}
- 10:43 done build follow r3: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 42, "cost_usd": 1.0285}
- 10:49 done build verify r1: {"complete": true, "matched_non_default": 23, "matched_default": 5, "questions": 36, "cost_usd": 1.573}
- 10:50 done build verify r2: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 36, "cost_usd": 1.7401}
- 10:50 done build verify r3: {"complete": true, "matched_non_default": 24, "matched_default": 5, "questions": 36, "cost_usd": 1.6592}
- 10:50 closing-the-gap arms finished; spent $63.47
- 11:20 closing-the-gap arms started at commit 4f70f8acd5; cap $75, spent $63.47
- 11:29 done build paneldraft r1: {"complete": true, "matched_non_default": 26, "matched_default": 5, "questions": 106, "cost_usd": 1.5242}
- 11:29 done build paneldraft r2: {"complete": true, "matched_non_default": 28, "matched_default": 5, "questions": 108, "cost_usd": 1.4105}
- 11:29 done build paneldraft r3: {"complete": true, "matched_non_default": 28, "matched_default": 5, "questions": 102, "cost_usd": 1.3848}
- 11:29 closing-the-gap arms finished; spent $67.79
- 12:00 closing-the-gap arms started at commit ca5c0b3774; cap $75, spent $67.79
- 12:09 done build panelguess r1: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 114, "cost_usd": 1.4504}
- 12:09 done build panelguess r2: {"complete": true, "matched_non_default": 31, "matched_default": 5, "questions": 108, "cost_usd": 1.5753}
- 12:10 done build panelguess r3: {"complete": true, "matched_non_default": 31, "matched_default": 5, "questions": 107, "cost_usd": 1.6478}
- 12:10 closing-the-gap arms finished; spent $72.47
- 13:11 closing-the-gap arms started at commit 95d699a0db; cap $80, spent $72.47
- 13:25 done build review r1: {"complete": false, "matched_non_default": 16, "matched_default": 5, "questions": 54, "cost_usd": 2.7051, "stopped": "spent $78.98 of $80; next step is estimated at $1.50"}
- 13:25 done build review r2: {"complete": true, "matched_non_default": 19, "matched_default": 5, "questions": 49, "cost_usd": 2.6332}
- 13:26 done build review r3: {"complete": false, "matched_non_default": 17, "matched_default": 5, "questions": 52, "cost_usd": 2.6259, "stopped": "spent $80.43 of $80; next step is estimated at $1.50"}
- 13:26 closing-the-gap arms finished; spent $80.43
- 13:40 names and future arms started at commit 05f135a789; cap $100, spent $80.43
- 13:51 done build panelnames r1: {"complete": true, "matched_non_default": 34, "matched_default": 5, "questions": 140, "cost_usd": 2.0146}
- 13:51 done build panelnames r2: {"complete": true, "matched_non_default": 36, "matched_default": 5, "questions": 146, "cost_usd": 1.805}
- 13:51 done build panelnames r3: {"complete": true, "matched_non_default": 34, "matched_default": 5, "questions": 143, "cost_usd": 1.8771}
- 14:00 done build panelfuture r1: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 111, "cost_usd": 1.6954}
- 14:01 done build panelfuture r2: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 115, "cost_usd": 1.7924}
- 14:01 done build panelfuture r3: {"complete": true, "matched_non_default": 30, "matched_default": 5, "questions": 113, "cost_usd": 1.7923}
- 14:01 names and future arms finished; spent $91.41
- 14:01 after-the-build arms started at commit c79c053963; cap $100, spent $91.41
- 14:19 done build reviewclient r1: {"complete": false, "matched_non_default": 29, "matched_default": 5, "questions": 69, "cost_usd": 3.4373, "stopped": "spent $99.80 of $100; next step is estimated at $1.50"}
- 14:19 done build reviewclient r2: {"complete": false, "matched_non_default": 28, "matched_default": 5, "questions": 68, "cost_usd": 3.5519, "stopped": "spent $99.80 of $100; next step is estimated at $1.50"}
- 14:19 done build reviewclient r3: {"complete": false, "matched_non_default": 30, "matched_default": 5, "questions": 69, "cost_usd": 3.5625, "stopped": "spent $101.96 of $100; next step is estimated at $1.50"}
- 14:19 SKIPPED build reviewfix r1: estimated $3.00, $-1.96 left unreserved
- 14:19 SKIPPED build reviewfix r2: estimated $3.00, $-1.96 left unreserved
- 14:19 SKIPPED build reviewfix r3: estimated $3.00, $-1.96 left unreserved
- 14:19 SKIPPED build selfcheck r1: estimated $2.00, $-1.96 left unreserved
- 14:19 SKIPPED build selfcheck r2: estimated $2.00, $-1.96 left unreserved
- 14:19 SKIPPED build selfcheck r3: estimated $2.00, $-1.96 left unreserved
- 14:19 after-the-build arms finished; spent $101.96
- 14:20 after-the-build arms started at commit 8dc11a070f; cap $120, spent $101.96
- 14:42 done build reviewfix r1: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 55, "cost_usd": 4.2284}
- 14:42 done build reviewfix r2: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 55, "cost_usd": 4.6565}
- 14:42 done build reviewfix r3: {"complete": true, "matched_non_default": 29, "matched_default": 5, "questions": 55, "cost_usd": 3.9179}
- 14:42 SKIPPED build selfcheck r3: estimated $2.00, $1.24 left unreserved
- 14:42 FAILED build selfcheck r1: , in run
    return stage2.run(arm, rep, SOURCE, extra=EXTRA[arm])
           ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/stephenkiers/Repositories/planning-bench/harness/ch2/stage2.py", line 150, in run
    c.room(BUDGET if kind != "while" else BUDGET * 2)
    ~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/stephenkiers/Repositories/planning-bench/harness/ch2/common.py", line 52, in room
    raise CapReached(f"spent ${now:.2f} of ${CAP:.0f}; next step is estimated at ${estimate:.2f}")
common.CapReached: spent $114.76 of $120; next step is estimated at $6.00

- 14:42 FAILED build selfcheck r2: , in run
    return stage2.run(arm, rep, SOURCE, extra=EXTRA[arm])
           ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/stephenkiers/Repositories/planning-bench/harness/ch2/stage2.py", line 150, in run
    c.room(BUDGET if kind != "while" else BUDGET * 2)
    ~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/stephenkiers/Repositories/planning-bench/harness/ch2/common.py", line 52, in room
    raise CapReached(f"spent ${now:.2f} of ${CAP:.0f}; next step is estimated at ${estimate:.2f}")
common.CapReached: spent $114.76 of $120; next step is estimated at $6.00

- 14:42 after-the-build arms finished; spent $114.76
