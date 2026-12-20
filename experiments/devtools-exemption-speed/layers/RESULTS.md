# Results, 2026-12-20

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, 16 cores (12 performance, 4 efficiency), 48 GB.
**macOS 27.3 (build 26C62)**, XProtect 5380 (installed 2026-12-19), SIP on, AC power.
Rust 1.95.0, cargo-nextest 0.9.154, Apple clang 21.0.0, Python 3.14.6. Full record:
[`runs/2026-12-20-103057/environment.json`](runs/2026-12-20-103057/environment.json).

Run 10:30 to 12:15 local, daytime, owner away from the desk (screen locked part of the time). Every arm
passed its arm check: control 125.9 to 136.7 ms per new script, exempt 4.0 to 4.2 ms. Order alternated
each round. All tables are medians across rounds unless marked.

## Headline

- **The scan costs about 0.1 to 0.15 s per new program, library or script, and nothing after.** Without the
  exemption each newly written program took 113 to 144 ms to start; with it, 2.4 to 4.8 ms. Running the same
  program a second time took about 2 ms either way.
- **Scans run in parallel, not one at a time.** 1,000 new programs started all at once took 6.3 s without
  the exemption (1.2 s with it), against 135 s one after another. That is about 20 scans at once on this
  Mac. The "single thread" claim in the Cargo PR is not reproduced on macOS 27.3.
- **New libraries are scanned too.** `dlopen` of a freshly written C library: 115 ms without, 1.1 ms with.
- **tokio's tests (pinned, public): 6.6% faster with the exemption** (3 pairs: -7.3%, -5.4%, -6.8%). The
  build did not change; the test and doctest phases, which start many new binaries, did.
- **claude-helpers' Python tests: 9.2% faster, one pair**, run at very different loads (see below). Weak.

## Probe (3 rounds per arm)

| What starts | N | How | Without (ms each) | With (ms each) | Without, wall | With, wall |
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
round: about 68 to 75 s without, 6 s with.

Round to round the "one at a time" rows varied by under 15%. The one outlier: round 1's 1,000 all at
once took 10.7 s (median 157 ms), against 6.3 s in rounds 2 and 3.

## tokio 1.54.2 (3 pairs)

Pinned at `6eb667dfcfb290b906e40949bb2eccf27a6212fc` with a committed lockfile and Rust 1.95.0
([`pins/tokio/`](pins/tokio/)); clean target each arm, all features plus `test-util`, offline.

| Phase | Without | With | Change | CPU without | CPU with | Scanner CPU without / with |
|---|---|---|---|---|---|---|
| Build (workspace tests) | 12.7 s | 12.9 s | +1.6% | 147 s | 148 s | 0.9 / 0.3 s |
| `cargo nextest run` (2,087 tests) | 15.6 s | 13.7 s | -12% | 42 s | 41 s | 12.0 / 3.6 s |
| Doctests (749 run) | 21.9 s | 20.2 s | -7.8% | 117 s | 121 s | 10.3 / 1.7 s |
| **Total** | **50.2 s** | **46.9 s** | **-6.6%** | 306 s | 310 s | |

Every phase passed in all six arms. Per pair: -7.3%, -5.4%, -6.8% (3 of 3 faster).

## claude-helpers Python tests (1 pair)

The public claude-helpers runner (linked from the bench README)
(`tests/run_all.py`) at `7a89a9fd3d8759e7de7d4529319a398edabff85d`: 156.4 s without, 142.0 s with
(-9.2%). Both passed. **One pair only, and the load differed**: the 1-minute load had a median of 32 in
the control arm and 26 in the exempt one, because the suite itself saturates the machine. Treat it as a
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
`fseventsd`), which is probably indexing the files the arms write, plus `loginwindow`, `spindump` and
`searchpartyd` around a screen lock (probe round 2 control, tokio round 3 exempt). No arm was dropped.
Per-arm detail: [`runs/2026-12-20-103057/digest.md`](runs/2026-12-20-103057/digest.md).

## Against the study's 10% rule

The rule (at least 10% wall clock) was written for Lotl's full check, not for tokio. On tokio's suite the
exemption saves 6.6%, all of it in the test phases; the build gains nothing. How much a suite gains is
roughly (new binaries and scripts it starts) × 0.13 s, divided by its wall time, less whatever the
scans overlap with other work.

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
