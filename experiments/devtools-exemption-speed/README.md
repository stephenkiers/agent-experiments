# Does turning off the macOS first-run scan speed up a local check gate?

A side experiment, outside the planning bench. It measures the machine, not an agent. Run from
2026-12-10 to 2026-12-20 on one Apple M3 Max MacBook Pro.

macOS scans each newly written executable the first time it runs. An app added under Privacy &
Security, Developer Tools, skips that scan for the processes it starts. Check gates for agent work
write and run many new scripts and binaries, so the scan could be a real cost.

**Terms used here.** **Scanning** is the macOS default: XProtect checks every new program on its first
run. **Not scanning** means the terminal (and everything it starts) is listed under Developer Tools, so
that check is skipped; this is "the Developer Tools exemption". Raw data files keep the harness's
original keys: `control` is scanning, `exempt` is not scanning.

"The private app" below is Lotl. Its check gate is the suite measured here; its code, test names and logs
stay private.

## Conclusion (2026-12-20)

**Leave scanning on. We do not recommend the Developer Tools exemption.**

- **The gain is under the bar.** On real suites, not scanning saved 5 to 7%: 6.6% on tokio's pinned test
  suite (3 of 3 pairs, see [`layers/RESULTS.md`](layers/RESULTS.md)) and 5.0% on Lotl's full check
  (10 of 10 pairs, the 2026-12-19 rerun below). The rule set before any run asked for at least 10%.
- **The cost is real but small per program.** The scan adds about 0.1 to 0.15 s to the first run of each
  new program, script or library, and nothing after. A suite gains roughly (new programs it starts) ×
  0.13 s, less whatever overlaps with other work.
- **The security cost is broad.** The exemption skips the scan for everything started from that
  terminal, including package install scripts, downloaded binaries and code an agent has just written.
  The security risk was not measured, and with the speed gain under the bar it did not need to be.

## Hypothesis and decision rule

- **Hypothesis:** the first-run scan slows our process-heavy checks.
- **Rule, written before any run** (in the issue that asked the question): recommend the exemption
  in the docs only if it gains **at least 10% wall-clock** *and* the security risk is acceptable.
  Otherwise record the number and close.
- No numeric prediction was committed for this experiment.

**2026-12-20: layered harness.** A probe of the scan itself, a pinned public suite (tokio) and a slot for
your own suite, with the Mac, macOS build, XProtect version and load recorded for every run. See
[`layers/`](layers/README.md): [results](layers/RESULTS.md), [every earlier run and its
confounders](layers/PAST-RUNS.md), and [prior art](layers/PRIOR-ART.md).

## First run (2026-12-15)

*Superseded. A [rerun with matched arms](#rerun-2026-12-19-both-arms-started-the-same-way) measured 5%.*

**On a quiet machine, the private app's full check was 13% faster when not scanning (10 of 10
pairs).** This run had arms that were started differently and checks that stopped early (see Limits).

Overnight 2026-12-15, load about 5 to 10, 10 pairs, medians in seconds:

| Measure | Scanning | Not scanning | Median per-pair change | Pairs faster when not scanning |
|---|---|---|---|---|
| Whole check | 261 | 228 | **-13.2%** (-14.5 to -11.1) | 10/10 |
| Setup script | 79 | 71 | -10.8% (-18.1 to -2.9) | 10/10 |
| Shell tests (one step of the check) * | 94 | 51 | about -45% | |
| Scanner CPU during the check | 95 | 10 | -89% | 10/10 |
| Rust compile steps, TypeScript tests, typecheck * | | | about unchanged | |

\* Step timings were read from the check logs on 2026-12-15. Those logs were later lost, so these two
rows cannot be recomputed from `data/`. The other rows can.

Time to run one newly written script: about 200 ms when scanning, about 5 ms when not.

### Other measurements

| Where | Machine | Scanning | Not scanning | Pairs |
|---|---|---|---|---|
| Private app, full check, by hand, 2026-12-10 | busy | 302 s | 285 s (-7.2%, -3.5%) | 2 |
| claude-helpers, `tests/run_all.py` | not quiet | 452 s | 476 s | 1 |

The claude-helpers pair showed no gain. It is one pair, and its raw output was not kept.

### Limits

- **Every scanning check in the overnight run failed, and every not-scanning check passed.** So the
  harness's own summary counts 0 valid pairs, and the table above was computed outside it.
- **The cause of the failures is only partly known.** One permission-handling test was seen failing
  in 3 of the 10 scanning logs. The other 7 logs were not checked for it before they were lost.
- **So the scanning arm may have done less work.** The check runs two lanes at once, and a lane stops
  at its first failure. If tests were skipped, the scanning time is too short and the gain is
  understated. This has not been verified.
- **The two arms differed in more than the scan.** The scanning arm was started by `launchd` (no
  terminal, its own permissions and file-descriptor limit). The not-scanning arm ran in an exempt `tmux`
  server with a small, clean environment.
- **The recorded CPU seconds for the check are not usable.** They read about 735 s scanning and 5 s not
  scanning, while wall times of the compile and test steps match. We cannot explain this.
- One machine, one operating system version, one private code base at one commit.
- The load matters: 3 to 7% on a busy machine, 13% on a quiet one.

## The security side (not measured)

The exemption covers everything the exempt app starts: package install scripts, downloaded
binaries and code an agent has just written all run without that first-run scan. This experiment
measured speed only. It did not measure or estimate the added risk.

## Rerun (2026-12-19, both arms started the same way)

Both arms were `tmux` servers running the same commands with the same clean environment, file-descriptor
limit and commit. Only the scan differed. Same machine and private app, 10 pairs, medians, all logs
kept (in private). macOS had been upgraded from 26.6.2 to 27.3 two days before.

| Measure | Scanning | Not scanning | Median per-pair change | Pairs faster when not scanning |
|---|---|---|---|---|
| Whole check | 214 s | 203 s | **-5.0%** (-7.1 to -3.4) | 10/10 |
| Setup script | 64 s | 65 s | +1.9% (-0.8 to +13.6) | 3/10 |
| Scanner CPU during the check | 25 s | 11 s | -58% | 10/10 |
| Run one new script | 106 ms | 5 ms | | |
| Checks passed | 0 of 10 | 7 of 10 | | |

- **This is not a like-for-like gain.** Every scanning check stopped at the same Rust unit test, so 58 of
  the 114 Rust test binaries never ran while scanning. The full gain is probably larger than 5%.
- **Whether it reaches 10% is not settled.** Those binaries report about 16 s of test time in the
  not-scanning logs. Adding all of it to the scanning arm gives about 12%. That is an estimate made after
  seeing the results: it assumes all 16 s would lengthen the check. The tokio result (6.6%, every test
  run in both arms) points the same way as the measured 5%.
- The 3 failed not-scanning checks stopped in a shell test. Their other steps, including all Rust tests,
  finished, and their times are in line with the passing ones. Without them: -5.4% (7 pairs).
- **Two things from the first run did not show up.** The shell-test step took about the same in both arms
  (47 s and 46 s, 6 pairs), not 45% less, and setup was not faster. Why is not known. The scanning arm
  also ran the check much faster than in the first run (214 s against 261 s).
- Predictions (made before the run): all five were wrong as stated. Scanning probes were 103 to 123 ms,
  not above 150; scanner CPU fell 58%, not 80%; the check gained 5%, not 8 to 16% (though 10 of 10 pairs
  were faster); setup did not gain; and 3 not-scanning checks failed where at most 1 was predicted.
- Limits: one machine, one private code base, one commit, one night.

## Data

| Path | What it is |
|---|---|
| `layers/` | The layered harness and the 2026-12-20 run. |
| `data/2026-12-15-0100/` | The overnight run: one `result.json` per arm and the harness summary. |
| `data/2026-12-10-manual/steps.json` | Step timings of the two pairs run by hand. |
| `data/2026-12-10-0917/`, `2026-12-11-0100/`, `2026-12-14-1443/`, `trial-failed-format-check/` | Discarded runs, kept: a timeout under load, a freshness check failing in seconds, a trial at load 80 to 130, and a format-check failure. |
| `data/overnight.log` | The runner's log. |
| `scripts/` | The first harness. Point it at your own repo and commands. `bench.py` runs `git clean -qfdX` in its benchmark worktree, so use a throwaway one. |

Full check logs are not published: they come from a private code base.
