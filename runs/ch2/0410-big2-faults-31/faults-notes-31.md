# Notes on the faults for tickets 31 to 36

- 20 checks, 20 faults. No check turned out too weak for its fault, and none tests the wrong thing.
- `T36c` (`until=74`) is the only check written against an older tree: `"at": 73`, `old` taken from
  `kit/big2/trees/73/`. It needs `--trees kit/big2/trees`.
- How they were verified: the sandbox here refuses to bind any port, so `prove.py` could not be run as it
  stands. The same checks and `prove.prove()` were run with `Club.start` and `Club.call` replaced (in a
  scratch script, not in the kit) by a subprocess that feeds the build's real request handler over a pipe,
  with the real clock watcher. `server.py` and real HTTP were not exercised. Without faults all 20 pass
  (19 on service/, T36c on trees/73); with its fault each one fails, on the behaviour the fault breaks.
- Caution about the runner: where servers cannot start, `prove.py --only faults` reports every fault as
  ok, because a check that breaks (`check broke: PermissionError ...`) counts as failed. Look at
  `results` in the `--json` output, or run the checks on the unfaulted service first.
