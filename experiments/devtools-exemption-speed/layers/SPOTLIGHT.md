# SL1 results, 2026-12-24 (Spotlight indexing of the work folder, tokio, scanning on)

Spec: `queue/tests/120-SL1.md`. Plan: `plans/sl1.json` (3 rounds, 300 s minimum gap, `quiet_wait_s` 900). Runner: `sl1.py`
(a variant of `run.py`: both arms in the `xpoff` server, work folder passed per arm). Cap $0, no model calls.

**Machine:** MacBook Pro (Mac15,9), Apple M3 Max, macOS 27.3. Full record in the run folder's `environment.json`.

## Predictions (copied from the spec, unchanged)

1. The `noindex` folder holds 0 indexed files after every arm; `indexed` holds thousands.
2. mds/mds_stores/mdworker CPU during `indexed` arms is at least 3x that of `noindex` arms.
3. Wall-time gain for `noindex` is under 5% on tokio; most of Spotlight's work happens after the
   writes, on other cores.
4. If prediction 3 fails (gain of 5% or more), the cost is in the build phase, where most files are
   written.

## Spotlight state before the run

- `mdutil -s /`: Indexing enabled.
- `mdutil -s` on `~/planning-bench-work/spotlight/indexed` and `.../work.noindex`: "unknown indexing state" for both (the
  same answer as for any subfolder). A test file written into each and queried with `mdfind` was found in `indexed` and
  not in `work.noindex` (the file was removed afterwards), so `indexed` is not excluded.
- Privacy exclusions were not read (needs root) and not changed.
