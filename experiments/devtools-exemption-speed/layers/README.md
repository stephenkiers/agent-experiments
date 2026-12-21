# Layered harness for the Developer Tools exemption

Three layers, from cheapest and most controlled to most realistic:

1. **Probe** (`probe.py`): the scan itself. Times N newly written programs (10, 100, 1,000), run one
   after another and all at once, as scripts, C programs, an empty Rust program, 100 Cargo test
   binaries, and as freshly loaded C libraries (`dlopen`). Each copy gets a random 16-hex nonce and is
   re-signed (`codesign --force --sign -`), so no cached verdict applies. No test suite, nothing flaky.
2. **Public suite** (`tokio.json`): tokio at tag `tokio-1.54.2`
   (`6eb667dfcfb290b906e40949bb2eccf27a6212fc`), with a committed `Cargo.lock` and Rust 1.95.0
   (`pins/tokio/`). Clean build, `cargo nextest run`, doctests, each timed with wall and CPU.
3. **Your own suite** (`private-suite.example.json`): copy it, fill in repo, commit and commands. Keep
   the config and its results out of public repos if the suite is private.

Plus a Python check: `python-claude-helpers.json` runs the public
claude-helpers test runner (the public repo linked from the bench README) at a pinned commit.

## How the two arms differ

**Scanning** is the macOS default: XProtect checks each new program on its first run. **Not scanning**
means the Developer Tools exemption applies. In files and code the arms keep their original keys:
`control` is scanning, `exempt` is not scanning.

- **Not scanning (`exempt`):** a tmux server named `xptest` that you start from a terminal listed under Privacy &
  Security > Developer Tools (`tmux -L xptest new -d -s keep`). It inherits the terminal's exemption.
- **Scanning (`control`):** a tmux server named `xpoff` that `run.py` starts from inside a `launchd` job, so everything
  it runs is scanned.
- Both run the same command with `env -i`, the same PATH, HOME, `TMPDIR=/private/tmp` and
  `ulimit -n 10240`. Arms alternate order each round.
- **Arm check:** before each arm, 15 new scripts are timed. Median over 40 ms means scanned. An arm
  whose check disagrees with its label is marked `arm_valid: false`.

No macOS security setting is changed by any script here.

## Running

```sh
python3 probe.py prepare ~/planning-bench-work/xprotect.noindex/templates   # once; compiles the probe programs
                                                          # (run.py reads XP_WORK, default ~/planning-bench-work/xprotect.noindex)
python3 suite.py setup tokio.json                        # once; clones and pins tokio, fetches crates
tmux -L xptest new -d -s keep                            # from your exempt terminal
python3 run.py launch plans/today.json --note "why"      # returns the run folder; runs under launchd
python3 sampler.py summary runs/<stamp>/samples.jsonl    # load during the run
```

`run.py` holds the Mac awake with `caffeinate` only while it runs, waits for the 1-minute load to fall
below 3.0 before each round (at most `quiet_wait_s`, default 20 minutes; 2 minutes before the second
arm), and records whether it got there.

The default work folder ends in `.noindex`, so Spotlight does not index the programs and builds the
arms write. Before 2026-12-20 it was a normal folder, and Spotlight indexing added load during that
run (see [RESULTS.md](RESULTS.md#confounders)). Set `XP_WORK` to use another folder; keep the `.noindex`
ending unless you are measuring Spotlight.

## What every run writes

| File | What it is |
|---|---|
| `environment.json` | Mac model, chip, cores, RAM, macOS version and build, XProtect version, SIP, power, uptime, tool versions (`env.py`). |
| `samples.jsonl` | Every 5 s: load, free memory, top processes, scanner CPU (`sampler.py`). |
| `<n>-<step>/r<k>-<arm>/` | `check.json` (arm check), the arm's JSON result, phase logs. |
| `summary.json` | One row per arm: exit, arm check, validity, load at start. |

## Other files

- [PAST-RUNS.md](PAST-RUNS.md): every earlier run and what may have confounded it.
- [PRIOR-ART.md](PRIOR-ART.md): published measurements, verified quotes, and which ones we reproduce.
- [RESULTS.md](RESULTS.md): the 2026-12-20 run.
