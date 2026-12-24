Environment: `{"cpu_count": 16, "load_1_5_15": [5.77, 14.97, 49.44], "mac": {"Chip": "Apple M3 Max", "Memory": "48 GB", "Model Identifier": "Mac15,9", "Model Name": "MacBook Pro", "Total Number of Cores": "16 (12 Performance and 4 Efficiency)"}, "macos": {"build": "26C62", "kernel": "27.3.0", "version": "27.3"}, "power": "'AC Power'", "recorded_at": "2026-12-24T09:50:47-06:00", "sip": "System Integrity Protection status: enabled.", "tools": {"bun": "1.3.14", "cargo": "cargo 1.95.0 (f2d3ce0bd 2026-03-21)", "cargo_nextest": "cargo-nextest 0.9.154 (9849ad241 2026-12-14)", "clang": "Apple clang version 21.0.0 (clang-2100.5.3.3)", "claude_code": "2.1.358 (Claude Code)", "git": "git version 2.54.0 (Apple Git-157)", "node": "v24.19.0", "python3": "Python 3.14.6", "rustc": "rustc 1.95.0 (59807616e 2026-04-14)", "tmux": "tmux 3.7c"}, "uptime": "9:50  up 6 days, 10:52, 11 users, load averages: 5.77 14.97 49.44", "xprotect": {"installed": "2026-12-19 15:37:49 +0000", "version": "5380"}}`

## python

| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |
|---|---|---|---|---|---|---|---|
| 1 | scanning | True | 141.9 | 2.86 | 97.8 / 115.81 (outside: corespotlightd, fseventsd, mds, mds_stores) | 96.6 | 6.0 |
| 1 | not scanning | True | 4.2 | 16.97 | 76.68 / 100.05 (outside: coreaudiod, fseventsd, mds_stores, spotlightknowledged.updater) | 100.0 | 3.6 |

| Phase | Scanning wall s | Not scanning wall s | Scanning CPU s | Not scanning CPU s | Exits (scanning / not scanning) |
|---|---|---|---|---|---|
| test | 147.0 | 144.7 | 1568.5 | 1591.8 | [0] / [0] |
| total | 147.0 | 144.7 | 1568.5 | 1591.8 | [True] / [True] |

Per-pair change in total wall (not scanning vs scanning, %): [-1.6]

## Load over the whole run

`{"samples": 129, "from": "2026-12-24T09:50:47-06:00", "to": "2026-12-24T10:01:42-06:00", "load1_median": 28.14, "load1_max": 115.81, "load1_over_4_pct": 90.7, "mem_free_pct_min": 80, "gaps_over_3x": [], "processes_at_50pct_cpu_or_more": {"PerfPowerServicesSignpostReader": 39, "fseventsd": 29, "Python": 23, "mds_stores": 17, "(Python)": 3, "ps": 2, "com.apple.WebKit.WebContent": 2, "corespotlightd": 2, "mds": 2, "find": 1}, "scanner_cpu_s_delta": {"syspolicyd": 11.8, "XProtect": 0.0, "XprotectService": 0.5, "trustd": 1.3}}`

