# Does the macOS Developer Tools exemption speed up a local check gate?

A side experiment, outside the planning bench. It measures the machine, not an agent. Run from
2026-12-10 to 2026-12-15 on one Apple M3 Mac.

macOS scans each newly written executable the first time it runs. An app added under Privacy &
Security, Developer Tools, skips that scan for the processes it starts. Check gates for agent work
write and run many new scripts and binaries, so the scan could be a real cost.

## Hypothesis and decision rule

- **Hypothesis:** the first-run scan slows our process-heavy checks.
- **Rule, written before any run** (in the issue that asked the question): recommend the exemption
  in the docs only if it gains **at least 10% wall-clock** *and* the security risk is acceptable.
  Otherwise record the number and close.
- No numeric prediction was committed for this experiment.

## Result

**On a quiet machine, the private app's full check was 13% faster with the exemption (10 of 10
pairs). That passes the 10% bar. The security half of the rule has not been decided.**

Overnight 2026-12-15, load about 5 to 10, 10 pairs, medians in seconds:

| Measure | Off | On | Median per-pair change | Pairs faster with it on |
|---|---|---|---|---|
| Whole check | 261 | 228 | **-13.2%** (-14.5 to -11.1) | 10/10 |
| Setup script | 79 | 71 | -10.8% (-18.1 to -2.9) | 10/10 |
| Shell tests (one step of the check) * | 94 | 51 | about -45% | |
| Scanner CPU during the check | 95 | 10 | -89% | 10/10 |
| Rust compile steps, TypeScript tests, typecheck * | | | about unchanged | |

\* Step timings were read from the check logs on 2026-12-15. Those logs were later lost, so these two
rows cannot be recomputed from `data/`. The other rows can.

Time to run one newly written script: about 200 ms without the exemption, about 5 ms with it.

### Other measurements

| Where | Machine | Off | On | Pairs |
|---|---|---|---|---|
| Private app, full check, by hand, 2026-12-10 | busy | 302 s | 285 s (-7.2%, -3.5%) | 2 |
| claude-helpers, `tests/run_all.py` | not quiet | 452 s | 476 s | 1 |

The claude-helpers pair showed no gain. It is one pair, and its raw output was not kept.

## Limits

- **Every "off" check in the overnight run failed, and every "on" check passed.** So the harness's own
  summary counts 0 valid pairs, and the table above was computed outside it.
- **The cause of the failures is only partly known.** One permission-handling test was seen failing
  in 3 of the 10 "off" logs. The other 7 logs were not checked for it before they were lost.
- **So "off" may have done less work than "on".** The check runs two lanes at once, and a lane stops
  at its first failure. If tests were skipped, the "off" time is too short and the gain is
  understated. This has not been verified.
- **The two arms differed in more than the exemption.** "Off" was started by `launchd` (no terminal,
  its own permissions and file-descriptor limit). "On" ran in an exempt `tmux` server with a small,
  clean environment.
- **The recorded CPU seconds for the check are not usable.** They read about 735 s off and 5 s on,
  while wall times of the compile and test steps match. We cannot explain this.
- One machine, one operating system version, one private code base at one commit.
- The load matters: 3 to 7% on a busy machine, 13% on a quiet one.

## The security side (not measured)

The exemption covers everything the exempt app starts: package install scripts, downloaded
binaries and code an agent has just written all run without that first-run scan. This experiment
measured speed only. It did not measure or estimate the added risk.

## Next

Rerun with both arms started the same way, so that only the exemption differs, and keep the logs.

## Data

| Path | What it is |
|---|---|
| `data/2026-12-15-0100/` | The overnight run: one `result.json` per arm and the harness summary. |
| `data/2026-12-10-manual/steps.json` | Step timings of the two pairs run by hand. |
| `data/2026-12-10-0917/`, `2026-12-11-0100/`, `2026-12-14-1443/`, `trial-failed-format-check/` | Discarded runs, kept: a timeout under load, a freshness check failing in seconds, a trial at load 80 to 130, and a format-check failure. |
| `data/overnight.log` | The runner's log. |
| `scripts/` | The harness. Point it at your own repo and commands. `bench.py` runs `git clean -qfdX` in its benchmark worktree, so use a throwaway one. |

Full check logs are not published: they come from a private code base.
