# Results, 2026-12-20

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 16 cores (12 performance, 4 efficiency), 48 GB.
**macOS 27.3 (build 26C62)**, XProtect 5380 (installed 2026-12-19), SIP on, AC power.
Rust 1.95.0, cargo-nextest 0.9.154, Apple clang 21.0.0, Python 3.14.6. Full record:
[`runs/2026-12-20-103057/environment.json`](runs/2026-12-20-103057/environment.json).

Run 10:30 to 12:15 local, daytime, owner away from the desk (screen locked part of the time). Every arm
passed its arm check: scanning 125.9 to 136.7 ms per new script, not scanning 4.0 to 4.2 ms. Order alternated
each round. All tables are medians across rounds unless marked.

**Scanning** is the macOS default (XProtect checks each new program on first run). **Not scanning** is the
Developer Tools exemption. Raw files use `control` for scanning and `exempt` for not scanning.

## Headline

- **The scan costs about 0.1 to 0.15 s per new program, library or script, and nothing after.** When
  scanning, each newly written program took 113 to 144 ms to start; when not scanning, 2.4 to 4.8 ms. Running the same
  program a second time took about 2 ms either way.
- **Scans run in parallel, not one at a time.** 1,000 new programs started all at once took 6.3 s when
  scanning (1.2 s when not), against 135 s one after another. That is about 20 scans at once on this
  Mac. The "single thread" claim in the Cargo PR is not reproduced on macOS 27.3.
- **New libraries are scanned too.** `dlopen` of a freshly written C library: 115 ms scanning, 1.1 ms not scanning.
- **tokio's tests (pinned, public): 6.6% faster when not scanning** (3 pairs: -7.3%, -5.4%, -6.8%). The
  build did not change; the test and doctest phases, which start many new binaries, did.
- **claude-helpers' Python tests: 9.2% faster, one pair**, run at very different loads (see below). Weak.

## Probe (3 rounds per arm)

| What starts | N | How | Scanning (ms each) | Not scanning (ms each) | Scanning, wall | Not scanning, wall |
|---|---|---|---|---|---|---|
| New shell script | 10 | one at a time | 133 | 4.8 | 1.3 s | 0.05 s |
| New shell script | 100 | one at a time | 128 | 4.0 | 12.9 s | 0.42 s |
| New shell script | 100 | all at once | 113 | 11.4 | 0.80 s | 0.12 s |
| New C program | 10 | one at a time | 126 | 2.5 | 1.3 s | 0.03 s |
| Same 10, second run | 10 | one at a time | 2.1 | 1.9 | | |
| New C program | 10 | all at once | 113 | 4.5 | 0.12 s | 0.01 s |
| New C program | 100 | one at a time | 128 | 2.4 | 12.8 s | 0.24 s |
| New C program | 100 | all at once | 110 | 9.4 | 0.78 s | 0.10 s |
| New C program | 1,000 | one at a time | 133 | 3.1 | 134.5 s | 3.3 s |
| New C program | 1,000 | all at once | 96 | 17.9 | 6.3 s | 1.2 s |
| New C library, `dlopen` | 10 | in one process | 117 | 0.67 | 1.2 s | 0.01 s |
| New C library, `dlopen` | 100 | in one process | 115 | 1.1 | 11.7 s | 0.11 s |
| Empty Rust `fn main` | 10 | one at a time | 134 | 2.9 | 1.4 s | 0.03 s |
| Cargo test binaries | 100 | one at a time | 144 | 3.5 | 14.4 s | 0.35 s |

"All at once" uses a pool of 16 workers. Each program was a fresh copy with a random 16-hex nonce,
re-signed ad hoc, so no cached verdict applied. Scanner CPU (syspolicyd, XprotectService, trustd) per
round: about 68 to 75 s scanning, 6 s not scanning.

Round to round the "one at a time" rows varied by under 15%. The one outlier: round 1's 1,000 all at
once took 10.7 s (median 157 ms), against 6.3 s in rounds 2 and 3.

## tokio 1.54.2 (3 pairs)

Pinned at `6eb667dfcfb290b906e40949bb2eccf27a6212fc` with a committed lockfile and Rust 1.95.0
([`pins/tokio/`](pins/tokio/)); clean target each arm, all features plus `test-util`, offline.

| Phase | Scanning | Not scanning | Change | CPU scanning | CPU not scanning | Scanner CPU scanning / not |
|---|---|---|---|---|---|---|
| Build (workspace tests) | 12.7 s | 12.9 s | +1.6% | 147 s | 148 s | 0.9 / 0.3 s |
| `cargo nextest run` (2,087 tests) | 15.6 s | 13.7 s | -12% | 42 s | 41 s | 12.0 / 3.6 s |
| Doctests (749 run) | 21.9 s | 20.2 s | -7.8% | 117 s | 121 s | 10.3 / 1.7 s |
| **Total** | **50.2 s** | **46.9 s** | **-6.6%** | 306 s | 310 s | |

Every phase passed in all six arms. Per pair: -7.3%, -5.4%, -6.8% (3 of 3 faster).

## claude-helpers Python tests (1 pair)

The public claude-helpers runner (linked from the bench README)
(`tests/run_all.py`) at `7a89a9fd3d8759e7de7d4529319a398edabff85d`: 156.4 s scanning, 142.0 s not scanning
(-9.2%). Both passed. **One pair only, and the load differed**: the 1-minute load had a median of 32 in
the scanning arm and 26 in the not-scanning one, because the suite itself saturates the machine. Treat it as a
sign that Python suites that write and run new scripts can gain, not as a measured size.

## TypeScript

Not run. The probe shows why it may matter: Node itself is not new, but a freshly built native addon
(`.node`) or a newly written script with a shebang would pay about 0.1 s on its first load, like the
`dlopen` and script rows above. A suite that only runs `.ts` files inside one long-lived runtime would
not. We found no cheap public TypeScript suite worth pinning that builds native code per run, so only
Rust was tested in depth, with one Python pair as a check.

## Load during the run

The sampler took a reading every 5 s (1,223 samples, no gaps over 15 s). The 1-minute load had a median of
4.0 over the whole run. Each round's first arm waited for a load under 3.0 (up to 20 minutes; round 2 of the
probe gave up at 20 minutes, load 3.4); the second arm waited 2 minutes only, so it often started higher
(up to 6.3). The workload itself drives the load: tokio arms ran at 13 to 16, the Python arms at 26 to 32.

Outside processes at 50% CPU or more during an arm were mostly Spotlight (`mds`, `mds_stores`,
`fseventsd`), indexing the files the arms write (see Confounders), plus `loginwindow`, `spindump` and
`searchpartyd` around a screen lock (probe round 2 scanning, tokio round 3 not scanning). No arm was dropped.
Per-arm detail: [`runs/2026-12-20-103057/digest.md`](runs/2026-12-20-103057/digest.md).

## Confounders

- **Spotlight indexed our own work.** The bench work folder (where the probe writes its programs and the
  suites build) was not excluded from Spotlight: after the run, 13,584 items changed that day under its
  exemption-study subfolder were in the Spotlight index. The repository, Cargo and agent-config folders
  showed none. So most of the `mds`, `mds_stores` and `fseventsd` load in the digest came from the run
  itself. It appeared in both arms. In the probe it was heavier during the not-scanning rounds (load
  medians 6.0 to 8.1 against 3.9 to 5.4 scanning), which works against not scanning, so the probe's gap
  is, if anything, understated. In tokio the loads were mixed (12.6 to 16.1 against 12.9 to 14.3). The
  harness now defaults to a work folder ending in `.noindex`, which Spotlight skips, and a queued test
  measures Spotlight on its own.
- **Load differed per round.** Only the first arm of each round waited for a load under 3.0; the second
  waited 2 minutes at most. Start loads ranged 2.3 to 6.3.
- **One Mac, one macOS build (27.3, 26C62), one XProtect version (5380), one day.** Other Macs and
  macOS versions will differ; the 2026-12-15 run on 26.6.2 measured about 200 ms per new script against
  about 130 ms here.
- **Thermal state was not measured.** The arms alternated, which spreads any heat build-up across both.
- **Memory per arm was not measured.** The sampler records only machine-wide free memory, which never
  fell below 80%, so memory pressure did not limit either arm.
- **CPU.** The suites' own CPU was the same in both arms (tokio 306 s scanning, 310 s not scanning). The
  scanner processes (syspolicyd, XprotectService, trustd) added about 17 s of CPU per tokio run (23 s
  against 5.5 s) and 62 to 69 s per probe round. That CPU is spent outside the suite, so it shows up as
  machine load, not as suite CPU.
- **The arms are started differently.** Not scanning runs in a tmux server started from an exempt
  terminal; scanning runs in a tmux server started by a `launchd` job (`ProcessType` Interactive). Both
  use the same `env -i`, PATH, HOME, TMPDIR and `ulimit -n`. A second launch of the same program took
  2.1 ms scanning and 1.9 ms not, and build times matched (12.7 s and 12.9 s), so the start method adds
  little beyond the scan.
- **Python was one pair, at loads of 26 to 32.** A queued test repeats it with 5 pairs on a quiet machine.

## Against the study's 10% rule

The rule (at least 10% wall clock) was written for Lotl's full check, not for tokio. On tokio's suite, not
scanning saves 6.6%, all of it in the test phases; the build gains nothing. How much a suite gains is
roughly (new binaries and scripts it starts) × 0.13 s, divided by its wall time, less whatever the
scans overlap with other work.

**Conclusion: leave scanning on.** tokio (6.6%) and Lotl's rerun (5.0%) are both under the 10% bar, and
the exemption skips the scan for everything the terminal starts, including code an agent has just
written. See the study [README](../README.md#conclusion-2026-12-20).

## Changes from the plan

- tokio ran 3 pairs, not 1: a full arm took under a minute.
- The Cargo PR's "~180ms" and nextest's "0.2 seconds" were checked against the probe's `rust_empty` and
  `cargo100` rows rather than reproduced with their exact commands. See [PRIOR-ART.md](PRIOR-ART.md).

## Files

- `runs/2026-12-20-103057/`: plan, environment, samples, one folder per arm (`arm.log`, `check.json`,
  `result.json`, phase logs), `summary.json`, `digest.md`/`digest.json` (from `summarize.py`).
  Home paths in the logs were replaced with `~`. The two Python test logs (about 1.9 MB each) are not
  published; they were kept locally because the suite prints its own fixtures' paths and output.
- `runs/2026-12-20-102814/`: the quick dry run that proved both arms (N = 10 everywhere).

---

# XP2 results, 2026-12-24 (Python suite, five pairs, quiet machine)

Spec: `queue/tests/110-XP2.md`. Plan: `plans/xp2.json` (one step, 5 rounds, `quiet_wait_s` 900). Cap $0, no model calls.

## Predictions (copied from the spec, unchanged)

1. Every `exempt` arm check is under 40 ms and every `control` arm check is over 40 ms.
2. The median per-pair change is between -4% and -10% (not scanning faster), so under the 10% bar.
3. Suite CPU differs by under 3% between arms; the gap is mostly scanner wait, not work.

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 48 GB, macOS 27.3 (build 26C62), XProtect 5380, Python 3.14.6. Full record:
`runs/2026-12-24-043249/environment.json`. Work folder `~/planning-bench-work/xprotect.noindex/` (name ends in `.noindex`;
`mdutil -s` on it answered "unknown indexing state", the volume itself shows indexing enabled). The Mac was held awake
by `caffeinate -dimsu` inside the launchd job. Pinned commit 7a89a9fd, suite `python3 tests/run_all.py`.
Runs: `runs/2026-12-24-043249/` (rounds 1 to 5), `runs/2026-12-24-095046/` (one supplementary pair).

## Result

**Not scanning did not make the Python suite faster in any way that clears noise: median per-pair change +1.2% (not scanning
slightly slower) over 5 valid pairs, against the predicted -4% to -10%. The recommendation (leave scanning on) stands.**

| Pair | Run | Scanning wall s | Not scanning wall s | Change | Scanning CPU s | Not scanning CPU s | CPU change | Arm check ms (scan / no scan) | Exit (scan / no scan) | Start load (1st / 2nd arm) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | main r1 | 161.1 | 145.5 | -9.7% | 1565.2 | 1632.2 | +4.3% | 128.0 / 4.6 | 0 / 0 | 2.47 / 10.28 |
| 2 | main r2 | 143.6 | 145.6 | +1.4% | 1580.1 | 1620.9 | +2.6% | 160.0 / 5.1 | 0 / 0 | 2.85 / 12.5 |
| 3 | main r3 | 144.1 | 146.4 | +1.6% | 1588.6 | 1630.4 | +2.6% | 140.1 / 4.4 | 0 / **1** | 2.62 / 12.3 |
| 4 | main r4 | 144.3 | 146.1 | +1.2% | 1588.1 | 1626.9 | +2.4% | 134.6 / 4.7 | 0 / 0 | 2.8 / 12.09 |
| 5 | main r5 | 371.6 | no result | invalid | | | | 156.7 / not run | 0 / timeout | 2.47 / 19.04 |
| 5 (replacement) | supplement | 147.0 | 144.7 | -1.6% | 1568.5 | 1591.8 | +1.5% | 141.9 / 4.2 | 0 / 0 | 2.86 / 16.97 |

- Median wall change over the 5 valid pairs (1 to 4 and the replacement): **+1.2%** (values -9.7, +1.4, +1.6, +1.2, -1.6).
  Over rounds 1 to 4 alone: +1.3%. Pair 1 is the only one near the predicted size; it was the first pair of the day and its
  scanning arm ran 161 s against 143 to 147 s in every other scanning arm, so it looks like a slow first arm, not an effect.
- Scanning-arm wall time was 143.6 to 147.0 s in 5 of 6 valid arms and not-scanning 144.7 to 146.4 s in all 5. The two arms
  are inside 3 s of each other. The suite prints a "wall floor" of 84 s for its slowest single test file, and it is CPU-bound
  (about 1,600 CPU s on 16 cores), so the scans it triggers overlap with work and cost nothing visible.
- Scanner CPU (syspolicyd, XprotectService, trustd): 5.6 to 6.2 s scanning, 3.5 to 3.8 s not scanning.
- Suite CPU was 1.5% to 4.3% higher when not scanning (median +2.6%).

## Predictions checked

1. Arm checks: **held.** All 11 valid arms: not scanning 4.2 to 5.1 ms, scanning 128.0 to 160.0 ms. (Round 5 control also 156.7 ms.)
2. Median change between -4% and -10%: **wrong.** Median +1.2% over 5 pairs (+1.3% over 4). Only pair 1 (-9.7%) falls in range.
3. Suite CPU within 3% between arms: **held on the median** (+2.6%), but pair 1 was +4.3%, over the line. Also, the gap went the
   other way from the prediction's reason: not scanning used slightly more CPU, scanner wait did not show up as wall time.

## Departures and problems (all recorded, nothing deleted)

- **`runs/2026-12-24-042728/`: not counted.** The work folder had no claude-helpers clone because `suite.py setup python-claude-helpers.json`
  had not been run (the spec says the first run clones; the harness does not). Every arm exited 1 in 2 s with FileNotFoundError.
  I ran the documented setup step and relaunched. This is a harness gap, not the "suite broken at the pin" stop rule.
- **Power loss.** The owner's laptop battery died during the run. Round 5 exempt of `2026-12-24-043249` started 05:26 and hit
  the 60 minute arm timeout at 09:33 (its log shows the clock ran on, so the Mac was off or asleep). It has no result and is
  invalid. Round 5 control (started 05:18, 371.6 s against about 144 s) probably also ran into the start of the fault. Both
  are left in the folder and left out of the figures. The coordinator told me not to restart the test.
- **Supplementary pair** (`runs/2026-12-24-095046/`), run after the owner's instruction, labelled as the replacement for round 5.
  Control first, then exempt, the same order as round 5. Not part of the original plan, and decided after seeing 4 pairs.
  It waited 240 s for load under 3.0 (machine was catching up after waking) and then ran at 2.86.
- **Quiet rule not met for the second arm of every pair.** `run.py` waits at most 120 s before the second arm, and the first arm's
  own load (the suite drives the 1-minute load to 60 to 140) had not decayed, so every second arm started at load 10 to 19
  (`quiet: False`). First arms started at 2.5 to 2.9. Because arms alternate, this hits scanning and not scanning equally
  (scanning ran second in 2 of the 5 valid pairs, not scanning in 3).
- **Load was never low during an arm.** 1-minute load median was 63 to 98 in every arm, about 96% of samples over 4, mostly the
  suite itself plus `fseventsd` and `mds_stores` (Spotlight events on the work folder). The "quiet machine" in the title means
  quiet at the start, not during. The stop rule on load did not fire: the 1-minute load went under 8 at some point in each wait I watched.
- Tower (a `tower up` process, about 1 to 20% CPU) was running throughout; I did not stop it, since I did not start it.
- **Pair 3, not scanning, exited 1** (146.4 s). Every other arm exited 0. I did not find the failing test in the log; the
  stop rule needs both arms of a pair to fail, so the run continued. Left in the figures (its wall time matches the others).
- My own `caffeinate -dims` call was tied to a shell that exited at once; the launchd job's own `caffeinate -dimsu` held the Mac awake.
- The suite's test logs (1.9 MB each) are not committed (`layers/.gitignore`), as in the 2026-12-20 run: they print fixture paths.

## Limits

5 valid pairs on one Mac, one pinned suite, one day, with a power failure partway through. The CPU-bound suite gains nothing
visible; the earlier -9.2% (one pair, load 26 to 32) is not reproduced. A suite that starts many more new binaries than this one
(as tokio's does) is a different case. Per-arm detail: `runs/2026-12-24-043249/digest.md`, `runs/2026-12-24-095046/digest.md`.

---

# SL1, 2026-12-24 (Spotlight indexing of the work folder, tokio)

Full write-up in `SPOTLIGHT.md`. Three pairs of the tokio suite, scanning on in both arms, build output in a folder Spotlight
indexes against one named `.noindex`. Median wall change -1.3% (-1.3%, +1.0%, -3.2%); Spotlight CPU fell about 17x but
moved no wall time beyond noise. Recommendation: no need to move the work folder to `.noindex` for speed. Run folder `runs/2026-12-24-100607-sl1/`.
