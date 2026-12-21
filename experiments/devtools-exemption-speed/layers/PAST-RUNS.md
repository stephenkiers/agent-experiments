# Past runs and what may have confounded them

Every run of the exemption study before the layered harness, with each known confounder. All runs
used one Mac: a MacBook Pro (Mac15,9), Apple M3 Max, 16 cores, 48 GB. The private suite is Lotl's full
check gate at a fixed commit; its test names, logs and code are not published.

| Date | What ran | macOS | Machine | Pairs | Result | Kept? |
|---|---|---|---|---|---|---|
| 2026-12-10 | Lotl full check, by hand, arms started differently | 26.6.2 | busy | 2 | -7.2% and -3.5% | step timings only (`data/2026-12-10-manual/`) |
| 2026-12-10 09:17 | Lotl, first scripted try | 26.6.2 | busy | 1 | discarded: timeout under load | `data/2026-12-10-0917/` |
| 2026-12-11 01:00 | Lotl overnight | 26.6.2 | | 3 | discarded: a freshness check failed in seconds | `data/2026-12-11-0100/` |
| 2026-12-14 14:43 | Lotl trial | 26.6.2 | load 80 to 130 | 1 | discarded | `data/2026-12-14-1443/` |
| one evening, 2026-12-10 to 12-15 | claude-helpers `tests/run_all.py` | 26.6.2 | not quiet | 1 | 452 s scanning, 476 s not scanning (no gain) | numbers only; raw output not kept |
| 2026-12-15 01:00 | Lotl overnight | 26.6.2 | load about 5 to 10 | 10 | -13.2%, 10/10 pairs faster | `data/2026-12-15-0100/`; check logs later lost |
| **2026-12-17** | **macOS upgraded 26.6.2 → 27.3** | | | | | |
| 2026-12-19 overnight (DX1) | Lotl, both arms in tmux, same env | 27.3 | | 10 | -5.0%, 10/10 pairs faster | logs kept privately |

## Confounders

1. **The macOS upgrade on 2026-12-17.** Every run that showed 13% was on 26.6.2; the 5% rerun was on
   27.3. Scanner behaviour, the XProtect rules version, or both may have changed. The 2026-12-20 probe
   ran on 27.3 (XProtect 5380) only, so it cannot separate the OS from the other fixes in DX1.
2. **Flaky tests stopped the scanning checks early.** In the 12-15 run every scanning check failed and
   every not-scanning check passed; in DX1 every scanning check stopped at the same Rust unit test, so 58
   of 114 Rust test binaries never ran while scanning. The check stops a lane at its first failure, so the
   scanning arm did less work and its time is too short. Both results understate the gain by an unknown amount.
3. **The arms were started differently (12-10 to 12-15).** Scanning ran under `launchd` (no terminal, its
   own permissions and file-descriptor limit); not scanning ran in an exempt tmux server with a small clean
   environment. DX1 fixed this: both arms were tmux servers with the same `env -i`, PATH and
   `ulimit -n`; only the scan differed. The layered harness keeps that design.
4. **A busy machine.** The owner's apps, other agent sessions and builds ran alongside most runs. The
   gain read 3 to 7% busy and 13% quiet. No run before 2026-12-20 sampled load during the run; only the
   start load was noted.
5. **Lost logs.** The 12-15 step timings (shell tests -45%, compile and TypeScript unchanged) were read
   from check logs that were later deleted, so those two rows cannot be recomputed. The claude-helpers
   pair kept no raw output. The 12-15 scanning-arm failures were checked in only 3 of 10 logs before the loss.
6. **CPU accounting.** The 12-15 harness recorded about 735 s of check CPU scanning and 5 s not scanning, which cannot
   be right; it is unexplained and not used.

## What the layered harness changes

- A probe layer measures the scan itself (ms per new program) with no test suite and no flaky tests.
- A pinned public suite (tokio) replaces the private one for published numbers.
- Every run writes `environment.json` (Mac, macOS build, XProtect version, SIP, power, tools) and a
  load sample every 5 s, and the order of arms alternates each round.
- Each arm first times 15 new scripts and is marked invalid if it is not in the state it claims.
