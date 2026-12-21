Environment: `{"cpu_count": 16, "load_1_5_15": [2.33, 4.53, 4.79], "mac": {"Chip": "Apple M3 Max", "Memory": "48 GB", "Model Identifier": "Mac15,9", "Model Name": "MacBook Pro", "Total Number of Cores": "16 (12 Performance and 4 Efficiency)"}, "macos": {"build": "26C62", "kernel": "27.3.0", "version": "27.3"}, "power": "'AC Power'", "recorded_at": "2026-12-20T10:30:57-07:00", "sip": "System Integrity Protection status: enabled.", "tools": {"bun": "1.3.14", "cargo": "cargo 1.95.0 (f2d3ce0bd 2026-03-21)", "cargo_nextest": "cargo-nextest 0.9.154 (9849ad241 2026-12-14)", "clang": "Apple clang version 21.0.0 (clang-2100.5.3.3)", "claude_code": "2.1.353 (Claude Code)", "git": "git version 2.54.0 (Apple Git-157)", "node": "v24.19.0", "python3": "Python 3.14.6", "rustc": "rustc 1.95.0 (59807616e 2026-04-14)", "tmux": "tmux 3.7c"}, "uptime": "10:30  up 2 days, 12:32, 11 users, load averages: 2.33 4.53 4.79", "xprotect": {"installed": "2026-12-19 15:37:49 +0000", "version": "5380"}}`

## probe

| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |
|---|---|---|---|---|---|---|---|
| 1 | scanning | True | 125.9 | 2.33 | 3.92 / 6.08 (outside: talagentd) | 46.5 | 75.3 |
| 1 | not scanning | True | 4.2 | 3.37 | 6.73 / 7.07 (outside: mds) | 100.0 | 6.0 |
| 2 | not scanning | True | 4.2 | 3.39 | 5.98 / 6.24 (outside: mds) | 100.0 | 5.9 |
| 2 | scanning | True | 133.6 | 4.77 | 5.44 / 8.37 (outside: find, launchd, loginwindow, mds, searchpartyd) | 100.0 | 69.9 |
| 3 | scanning | True | 133.1 | 2.87 | 4.02 / 4.91 (outside: PerfPowerServices, loginwindow) | 53.7 | 67.7 |
| 3 | not scanning | True | 4.0 | 3.67 | 8.05 / 8.31 (outside: mds) | 100.0 | 6.2 |

| Kind | N | Mode | Scanning median ms | Not scanning median ms | Scanning wall ms | Not scanning wall ms |
|---|---|---|---|---|---|---|
| script | 10 | serial | 132.98 | 4.78 | 1343.5 | 52.4 |
| script | 10 | parallel | 117.12 | 6.56 | 298.5 | 18.0 |
| script | 100 | serial | 128.38 | 4.03 | 12939.7 | 421.4 |
| script | 100 | parallel | 112.58 | 11.44 | 799.7 | 122.6 |
| macho | 10 | serial | 126.31 | 2.47 | 1265.3 | 25.1 |
| macho_second_launch | 10 | serial | 2.09 | 1.91 | 22.0 | 19.1 |
| macho | 10 | parallel | 112.83 | 4.5 | 118.8 | 13.4 |
| macho | 100 | serial | 128.28 | 2.42 | 12847.7 | 242.6 |
| macho | 100 | parallel | 110.12 | 9.41 | 783.6 | 103.4 |
| macho | 1000 | serial | 132.85 | 3.12 | 134547.1 | 3321.7 |
| macho | 1000 | parallel | 96.47 | 17.91 | 6342.2 | 1218.9 |
| dylib | 10 | serial | 117.04 | 0.67 | 1174.7 | 10.0 |
| dylib | 100 | serial | 115.14 | 1.09 | 11699.2 | 113.1 |
| rust_empty | 10 | serial | 134.25 | 2.89 | 1357.8 | 29.5 |
| cargo100 | 100 | serial | 144.04 | 3.45 | 14398.3 | 345.6 |

Rounds per arm: scanning 3, not scanning 3.

## tokio

| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |
|---|---|---|---|---|---|---|---|
| 1 | scanning | True | 136.7 | 2.88 | 14.13 / 17.74 (outside: PerfPowerServices) | 90.9 | 23.5 |
| 1 | not scanning | True | 4.2 | 5.2 | 16.12 / 18.4 (outside: mds_stores) | 100.0 | 5.6 |
| 2 | not scanning | True | 4.1 | 2.83 | 12.57 / 16.27 (outside: mds, mds_stores) | 100.0 | 5.2 |
| 2 | scanning | True | 131.7 | 4.51 | 14.25 / 16.21 (outside: mds_stores) | 100.0 | 22.9 |
| 3 | scanning | True | 135.2 | 2.94 | 12.92 / 13.81 (outside: find, mds_stores) | 90.0 | 22.6 |
| 3 | not scanning | True | 4.2 | 4.08 | 13.37 / 15.68 (outside: find, loginwindow, mds, searchpartyd) | 88.9 | 5.5 |

| Phase | Scanning wall s | Not scanning wall s | Scanning CPU s | Not scanning CPU s | Exits (scanning / not scanning) |
|---|---|---|---|---|---|
| build | 12.7 | 12.9 | 146.8 | 148.1 | [0, 0, 0] / [0, 0, 0] |
| test | 15.6 | 13.7 | 41.7 | 41.3 | [0, 0, 0] / [0, 0, 0] |
| doctest | 21.9 | 20.2 | 117.2 | 120.5 | [0, 0, 0] / [0, 0, 0] |
| total | 50.2 | 46.9 | 305.5 | 309.9 | [True, True, True] / [True, True, True] |

Per-pair change in total wall (not scanning vs scanning, %): [-7.3, -5.4, -6.8]

## python

| Round | Arm | Valid | Arm check ms | Start load | Load median / max (outside processes at >=50% CPU) | >4 % | Scanner CPU s |
|---|---|---|---|---|---|---|---|
| 1 | scanning | True | 134.2 | 2.97 | 32.47 / 36.27 (outside: fseventsd, mds, mds_stores) | 100.0 | 7.1 |
| 1 | not scanning | True | 4.2 | 6.27 | 25.73 / 28.18 (outside: fseventsd, mds, mds_stores) | 100.0 | 3.7 |

| Phase | Scanning wall s | Not scanning wall s | Scanning CPU s | Not scanning CPU s | Exits (scanning / not scanning) |
|---|---|---|---|---|---|
| test | 156.4 | 142.0 | 1536.9 | 1583.5 | [0] / [0] |
| total | 156.4 | 142.0 | 1536.9 | 1583.5 | [True] / [True] |

Per-pair change in total wall (not scanning vs scanning, %): [-9.2]

## Load over the whole run

`{"samples": 1223, "from": "2026-12-20T10:30:57-07:00", "to": "2026-12-20T12:14:48-07:00", "load1_median": 4.02, "load1_max": 36.27, "load1_over_4_pct": 51.1, "mem_free_pct_min": 80, "gaps_over_3x": [], "processes_at_50pct_cpu_or_more": {"rustc": 37, "loginwindow": 27, "Python": 25, "spindump": 21, "ps": 20, "syspolicyd": 19, "mds": 14, "mds_stores": 14, "find": 10, "fseventsd": 10}, "scanner_cpu_s_delta": {"syspolicyd": 282.9, "XProtect": 0.0, "XprotectService": 80.8, "trustd": 7.1}}`

