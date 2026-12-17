# Test quality across arms (C = cowboy, H = haiku pipeline, F = flow3)

Method: tests diffed against each arm's merge-base with origin/main; test files run directly in temporary detached
worktrees (all removed). Cross matrix = every arm's tests against every arm's source (meaningful for 955, 921, 942;
the 919 arms add differently named modules, so cross-runs only show import errors). Revert = arm's non-test source put
back to base, arm's tests run. Raw data: matrix-955/921/919/942.json in this directory (matrix.py is the runner).
"M" in 955 = the later merged fix 9763ac26 (digit cap). Suite seconds are rough: 3-4 runs shared the machine.
For 955, F = 6ef810f2, H = 75703871, C = 31f4dfaa.

## Per-ticket per-arm table

| Ticket | Arm | Test lines added | Cases (approx) | Own suite s | Fails when fix reverted? | Notes |
|---|---|---|---|---|---|---|
| 955 | C | 28 (existing file) | 5, x2 interpreters | 7.4 | yes | Behavioural. Misses overflow: a 23-digit limit exits 3 with a shell error. |
| 955 | H | 45 (existing file) | ~7, x2 interpreters | 7.7 | yes | Behavioural, plus a test that locks in the overflow bug (asserts a 23-digit value "passes validation"). Fails against the merged fix. |
| 955 | F | 134 (new file) | ~45 checks | 1.6 | yes | Only arm that rejects overflow and leading zeros. Also pins message wording "(got 'X')" and 010 rejection, F's own design choices. Fails against C, H and the merged fix. |
| 921 | C | 62 | 2 (T26, T27) | 44 (whole file) | yes, both | T26 patches the module's own git wrapper (mock of itself) but asserts real outcomes. T27 is a real-git race, nearly line-for-line H's test. |
| 921 | H | 32 | 1 | 36 | yes | One real-git race test; strongest per line. |
| 921 | F | 259 (+1 line existing suite) | ~27 | 9 + 36 | yes | Race, 40-hex shape, rev-parse failure, abort failure. S4/S5 test defensive behaviour C and H lack; they fail against C and H source. |
| 919 | C | 132 | ~12 | 1.7 | n/a (new module, ImportError) | Behavioural sweep tests plus source-text "wiring" greps (no mkdtemp in file X). One vacuous branch (`if marker_known else True`). |
| 919 | H | 401 | ~40 | 1.4 | n/a (ImportError) | Same behaviours as C plus edge cases (non-object owner JSON, partial marker on young folder, min_age). Three source-grep wiring tests. |
| 919 | F | 1571 (3 new files + 43 in repoconfig) | ~57 | 123 | yes (repoconfig fails at revert) | Spawns real child processes, kills them, checks folders and registered worktrees are swept. Most behavioural; slow. |
| 942 | C | 197 | ~15 | 6.4 | yes | Real flow to merge gate plus CLI; one file. Misses defects 1-4 below. |
| 942 | H | 225 | ~15 | 2.7 | yes | Same shape as C; misses the same defects. |
| 942 | F | 1131 (10 files, 6 named "_blind") | ~46 | ~15 (+6 in touched suites) | yes | Covers limit waits, dead-driver, merge-gate check timing, runner call fields. 3 of its 10 suites FAIL on its own branch (fixture bugs): engine r2-3, runner FileExistsError (call-dir collision), ticket_metrics `e()` duplicate `secs`. Heavy overlap between "_blind" and non-blind files. |

## Answers

Did H write quality tests that C lacked?
- Modestly and not consistently. 921: H's one test is the same test C also wrote (C's T27); C added a weaker mocked T26.
  942: equal. 955: same as C, and it also encoded the overflow bug as expected behaviour (worse than C).
  919: yes, H added edge cases C lacked (corrupt and partial owner files, age threshold), at about 3x the volume.
- H and C missed the same defects everywhere. The spec-blind author and adversary rounds did not widen coverage beyond
  the cowboy on 955, 921 or 942.

Did F write quality tests the others lacked?
- Yes on substance. 955: only F rejects overflow. 921: only F tests non-40-hex and rev-parse failure. 942: only F's tests
  pin limit-wait, dead-driver and merge-gate check timing, which are the defects the 942 judge found in C and H
  (merge-gate check written without timing fields counts as 0 minutes; limit sleeps counted active; person stops
  counted as stopped; old untimed checks shown as 0s). 919: F alone kills real processes.
- Costs: 942 F shipped three red suites; F pins its own wording and design choices (955 raw-value echo, 010 rejection),
  so its tests fail against other valid fixes; volume is 5-12x C.

Tests that caught a real defect another arm shipped:
- 955: F's overflow test (and the merged fix's test) fail against C and H, both of which ship a 23-digit limit exiting 3
  with a bash error.
- 942: F's merge-gate, limit-wait and dead-driver tests cover what C and H got wrong (read from the judge's defect list;
  cross-runs against C/H source fail partly for API reasons, e.g. `stats_for(live=)`, so not a clean cross-run).
- 921: F's S4/S5 fail against C and H (no sha validation). Minor.
- H's 955 test would have blocked the correct fix (locks in the bug).

Volume waste:
- 942 F: ~1100 lines over 10 files, "_blind" duplicates of non-blind suites, 3 broken.
- 919 F: 1571 lines and about 2 minutes of suite time for a sweep helper; the real-process tests are valuable but the
  volume and time are high.
- 921 F: 259 lines in a new file where C/H used 32-62 in the existing file.
- 919 C and H: source-grep wiring tests (assert "mkdtemp" absent from a file) test text, not behaviour.
- 921 C: T26 mocks its own wrapper and overlaps T27.

Caveats: 919 revert and cross-runs are uninformative (different module names per arm). Case counts are estimates from
diff lines, except 955 where the harness reported 64 (C) and 72 (H) passes on the full file. Temporary worktrees were
removed by the runner; `git worktree list` shows none under the scratchpad.
