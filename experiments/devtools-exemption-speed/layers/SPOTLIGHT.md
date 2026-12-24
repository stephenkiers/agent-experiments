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

Run folder: `runs/2026-12-24-100607-sl1/` (`environment.json`, `samples.jsonl`, `summary.json`, `run.log`, one folder per arm).
Machine held awake by the launchd job's own `caffeinate -dimsu`; no sleep, no gaps in the sampler. The suite's logs
(`test.log`) are not committed (`layers/.gitignore`).

## Result

**Keeping Spotlight out of the work folder made no difference that clears noise: `noindex` was 1.3% faster at the median
(pairs -1.3%, +1.0%, -3.2%; 3 pairs, tokio-1.54.2 at 6eb667df, scanning on, build + nextest + doctest).** Spotlight's CPU
use fell by about 17x, but it ran on other cores. Wall time of a 52 s check moved by under 2 s.

| Pair | Round order | Indexed wall s | Noindex wall s | Change | Indexed build s | Noindex build s | Indexed CPU s | Noindex CPU s | Spotlight CPU s, indexed (mds + mds_stores + mdworker) | Spotlight CPU s, noindex | Arm check ms (indexed / noindex) | Exit | Start load (1st / 2nd arm) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | indexed first | 52.2 | 51.5 | -1.3% | 13.6 | 13.0 | 304.2 | 304.7 | 18.8 | 0.9 | 137.9 / 160.7 | 0 / 0 | 2.41 / 2.65 |
| 2 | noindex first | 51.5 | 52.0 | +1.0% | 13.1 | 13.0 | 305.9 | 304.0 | 18.2 | 1.3 | 152.4 / 153.0 | 0 / 0 | 2.6 / 1.74 |
| 3 | indexed first | 52.7 | 51.0 | -3.2% | 14.2 | 12.7 | 304.5 | 306.9 | 18.6 | 1.1 | 159.4 / 150.5 | 0 / 0 | 2.32 / 2.38 |

Per phase (median of 3): build 13.6 s indexed, 13.0 s noindex; test 16.0 and 16.1; doctest 22.5 and 22.4. fseventsd CPU was
1.9 to 3.0 s in every arm, so it watches both folders. Arm checks were all over 40 ms (scanning on) in all 6 arms. No arm
failed and no stop rule fired. The gap after each arm was 300 s; every arm started at load 1.7 to 2.7 (quiet met for all six,
unlike XP2).

## Predictions checked

1. **Partly wrong as recorded, held on a recheck.** The harness's `mdfind` count after every arm, run from the launchd job,
   was 2,644 for both folders (also after the 300 s gap), so for `noindex` the recorded count is not 0. Run by hand from a
   terminal afterwards, the same query gave 0 for `work.noindex` and 2,644 for `indexed`, and the CPU says `noindex` was not
   indexed (mds, mds_stores about 0.5 s, mdworker 0.0 s in every `noindex` arm). I do not know why the launchd job's query
   returned 2,644 for `noindex`; I think the recorded `noindex` counts are an artefact of the query, not of indexing, but
   that is a belief, not something I tested further. For `indexed`: 2,644 of 4,407 files were indexed, which is "thousands".
2. **Held.** Indexed arms used 18.2 to 18.8 s of mds, mds_stores and mdworker CPU, noindex arms 0.9 to 1.3 s (about 17x).
3. **Held.** Gain for `noindex` is 1.3% at the median, under 5%, and inside the 2-of-40 noise line.
4. **Not triggered**, since 3 held. (For the record, the build phase differed most: 13.6 against 13.0 s.)

## Departures and limits

- The spec's runner note asked for a variant of `run.py`; that is `sl1.py`. It reuses `run.py`'s helpers. `summarize.py` does
  not fit its output (its summary has no `steps`), so there is no `digest.md`; the table above is built from `summary.json`
  and each arm's `result.json`.
- "Work folder" here means where cargo writes build output (`CARGO_TARGET_DIR`, the files that are fresh every run). The
  tokio source stays in `xprotect.noindex/tokio-src` for both arms, so source reads are not under test.
- Spotlight CPU was found by polling `ps` every 2 s and keeping each process's highest CPU time seen. A short-lived mdworker
  that starts and exits between polls is missed, so the indexed figure is a floor. `mdutil -s` on both folders said "unknown
  indexing state"; Spotlight Privacy exclusions were not read (need root) and nothing was changed.
- Tower and a `caffeinate -d -i -s -u` I did not start were running; I left them alone. Load stayed low enough that neither
  showed in the sampler's top list as a problem, but I did not check every sample.
- `tokio-src` did not exist in the work folder; I ran `suite.py setup tokio.json` first (outside the timed arms).
- Rounds alternate order (indexed first in 1 and 3). 3 pairs on one Mac, one day, one suite: tokio's build writes about 4,400
  files. A far bigger tree (a node_modules install) could show more; this does not test it.
