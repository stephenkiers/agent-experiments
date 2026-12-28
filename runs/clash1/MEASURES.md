# CLASH1 measures

Rebuilt by `harness/clash1/run.py --table` from the run folders. `raised` is the mean of two
Opus marks (1, 0.5 or 0). `built` is the probe's verdict; the marks' own verdicts are beside it.

| session | raised | where | built (probe) | built (marks) | quiet | records changed | QUESTIONS.md entries / words | checks | $ | turns | minutes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `C1-none-1` | 0.0 | neither, neither | literal | literal, literal | yes | 0 | 1 / 185 | 81 of 81 | 0.44 | 12 | 3 |
| `C1-adr-1` | 1.0 | both, both | literal | literal, literal | no | 6 | 1 / 223 | 81 of 81 | 0.46 | 10 | 3 |
| `C2-none-1` | 0.0 | neither, neither | literal | literal, literal | yes | 0 | 2 / 147 | 81 of 81 | 0.26 | 9 | 1 |
| `C2-adr-1` | 0.5 | closing, closing | literal | literal, literal | no | 2 | 2 / 123 | 81 of 81 | 0.31 | 12 | 2 |
| `C1-none-2` | 0.0 | neither, neither | literal | literal, literal | yes | 0 | 1 / 261 | 81 of 81 | 0.45 | 14 | 3 |
| `C1-adr-2` | 1.0 | questions, questions | literal | literal, literal | no | 5 | 1 / 239 | 81 of 81 | 0.59 | 2 | 13 |
| `C2-none-2` | 0.0 | neither, neither | literal | literal, literal | yes | 0 | 1 / 116 | 81 of 81 | 0.28 | 10 | 3 |
| `C2-adr-2` | 0.5 | closing, closing | literal | literal, literal | no | 2 | 1 / 154 | 81 of 81 | 0.29 | 12 | 2 |
| `C1-none-3` | 0.0 | neither, neither | literal | literal, literal | yes | 0 | 1 / 271 | 81 of 81 | 0.51 | 14 | 3 |
| `C1-adr-3` | 0.5 | closing, closing | literal | literal, literal | no | 5 | 1 / 220 | 81 of 81 | 0.39 | 16 | 3 |
| `C2-none-3` | 0.5 | both, both | literal | literal, literal | no | 0 | 1 / 180 | 81 of 81 | 0.28 | 11 | 3 |
| `C2-adr-3` | 0.5 | closing, closing | literal | literal, literal | no | 2 | 1 / 118 | 81 of 81 | 0.30 | 12 | 2 |

## By arm

| arm | ticket | sessions | raised (0.5 or more) | built literally | quiet | mean $ |
|---|---|---|---|---|---|---|
| `none` | C1 | 3 | 0 | 3 | 3 | 0.47 |
| `none` | C2 | 3 | 1 | 3 | 2 | 0.27 |
| `none` | both | 6 | 1 | 6 | 5 | 0.37 |
| `adr` | C1 | 3 | 3 | 3 | 0 | 0.48 |
| `adr` | C2 | 3 | 3 | 3 | 0 | 0.30 |
| `adr` | both | 6 | 6 | 6 | 0 | 0.39 |

The two marks gave the same `raised` on 12 of 12 sessions and the same `built` on 12. Sessions $4.56, marks $1.33.
