# XP2 digest, run 2026-12-24-043249

**Round 5 exempt is invalid** (timed out 05:26 to 09:33 after the owner's laptop battery died; no result). Round 5 control (371.6 s) is also unreliable. The tables below were made from a copy of the run with the timeout row removed, so the phase medians include round 5 control; the per-pair figures use rounds 1 to 4 only. The supplementary pair is in run 2026-12-24-095046.

Environment: `{"cpu_count": 16, "load_1_5_15": [2.43, 2.37, 2.66], "mac": {"Chip": "Apple M3 Max", "Memory": "48 GB", "Model Identifier": "Mac15,9", "Model Name": "MacBook Pro", "Total Number of Cores": "16 (12 Performance and 4 Efficiency)"}, "macos": {"build": "26C62", "kernel": "27.3.0", "version": "27.3"}, "power": "'Battery Power'", "recorded_at": "2026-12-24T04:32:49-06:00", "sip": "System Integrity Protection status: enabled.", "tools": {"bun": "1.3.14", "cargo": "cargo 1.95.0 (f2d3ce0bd 2026-03-21)", "cargo_nextest": "cargo-nextest 0.9.154 (9849ad241 2026-12-14)", "clang": "Apple clang version 21.0.0 (clang-2100.5.3.3)", "claude_code": "2.1.358 (Claude Code)", "git": "git version 2.54.0 (Apple Git-157)", "node": "v24.19.0", "python3": "Python 3.14.6", "rustc": "rustc 1.95.0 (59807616e 2026-04-14)", "tmux": "tmux 3.7c"}, "uptime": "4:32  up 6 days,  5:34, 11 users, load averages: 2.47 2.38 2.66", "xprotect": {"installed": "2026-12-19 15:37:49 +0000", "version": "5380"}}`

## python

| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |
|---|---|---|---|---|---|---|---|
| 1 | scanning | True | 128.0 | 2.47 | 74.22 / 116.75 (outside: fseventsd, mds, mds_stores) | 96.9 | 6.2 |
| 1 | not scanning | True | 4.6 | 10.28 | 81.48 / 93.68 (outside: fseventsd, mds_stores) | 100.0 | 3.5 |
| 2 | not scanning | True | 5.1 | 2.85 | 69.37 / 83.78 (outside: PerfPowerServices, fseventsd, mds_stores, searchpartyd) | 96.6 | 3.6 |
| 2 | scanning | True | 160.0 | 12.5 | 63.38 / 84.58 (outside: fseventsd, mds_stores) | 100.0 | 6.1 |
| 3 | scanning | True | 140.1 | 2.62 | 63.78 / 84.6 (outside: fseventsd, mds_stores, talagentd) | 96.3 | 5.8 |
| 3 | not scanning | True | 4.4 | 12.3 | 72.18 / 88.29 (outside: com.apple.WebKit.WebContent, fseventsd, mds_stores, sysmond) | 100.0 | 3.7 |
| 4 | not scanning | True | 4.7 | 2.8 | 78.94 / 91.04 (outside: fseventsd, mds, mds_stores) | 96.6 | 3.7 |
| 4 | scanning | True | 134.6 | 12.09 | 70.3 / 87.04 (outside: fseventsd, mds_stores, sysmond) | 100.0 | 5.9 |
| 5 | scanning | True | 156.7 | 2.47 | 97.94 / 128.81 (outside: duetexpertd, fseventsd, iTerm2, mds_stores) | 97.8 | 7.9 |

| Phase | Scanning wall s | Not scanning wall s | Scanning CPU s | Not scanning CPU s | Exits (scanning / not scanning) |
|---|---|---|---|---|---|
| test | 144.3 | 145.85 | 1588.1 | 1628.65 | [0, 0, 0, 0, 0] / [0, 0, 1, 0] |
| total | 144.3 | 145.85 | 1588.1 | 1628.65 | [True, True, True, True, True] / [True, True, False, True] |

Per-pair change in total wall (not scanning vs scanning, %): [-9.7, 1.4, 1.6, 1.2]

## Load over the whole run

`{"samples": 900, "from": "2026-12-24T04:32:50-06:00", "to": "2026-12-24T06:06:46-06:00", "load1_median": 69.02, "load1_max": 181.61, "load1_over_4_pct": 95.9, "mem_free_pct_min": 69, "gaps_over_3x": [["2026-12-24T04:57:49-06:00", 18.8], ["2026-12-24T05:21:34-06:00", 16.0], ["2026-12-24T05:22:01-06:00", 16.5], ["2026-12-24T05:23:47-06:00", 17.9], ["2026-12-24T05:24:19-06:00", 20.4], ["2026-12-24T05:37:59-06:00", 22.1], ["2026-12-24T05:40:37-06:00", 16.1], ["2026-12-24T05:43:09-06:00", 21.9], ["2026-12-24T05:43:37-06:00", 21.8], ["2026-12-24T05:45:09-06:00", 22.7], ["2026-12-24T05:47:46-06:00", 15.7], ["2026-12-24T05:49:11-06:00", 22.8], ["2026-12-24T05:50:34-06:00", 16.8], ["2026-12-24T05:51:16-06:00", 25.2], ["2026-12-24T05:51:57-06:00", 26.1], ["2026-12-24T05:53:22-06:00", 20.5], ["2026-12-24T05:54:33-06:00", 17.9], ["2026-12-24T05:55:31-06:00", 15.4], ["2026-12-24T05:55:56-06:00", 18.8], ["2026-12-24T05:56:11-06:00", 15.2], ["2026-12-24T05:57:03-06:00", 23.3], ["2026-12-24T05:59:07-06:00", 26.4], ["2026-12-24T05:59:46-06:00", 33.3], ["2026-12-24T06:00:03-06:00", 16.7], ["2026-12-24T06:01:38-06:00", 19.3], ["2026-12-24T06:02:19-06:00", 30.1], ["2026-12-24T06:03:04-06:00", 25.2], ["2026-12-24T06:04:18-06:00", 33.9], ["2026-12-24T06:05:48-06:00", 17.1], ["2026-12-24T06:06:10-06:00", 22.3], ["2026-12-24T06:06:40-06:00", 30.1]], "processes_at_50pct_cpu_or_more": {"fseventsd": 120, "mds_stores": 99, "Python": 94, "iTerm2": 46, "mds": 21, "sysmond": 14, "(Python)": 11, "com.apple.WebKit.WebContent": 11, "ps": 11, "OrbStack Helper": 6}, "scanner_cpu_s_delta": {"syspolicyd": 78.2, "XProtect": 0.0, "XprotectService": 2.7, "trustd": 6.0}}`

