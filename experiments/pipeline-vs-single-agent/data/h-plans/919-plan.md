# #919 — flow3 throwaway temp folders and worktrees left behind by killed runs are never swept

## Problem

flow3 makes four kinds of throwaway temp folders with `tempfile.mkdtemp`. Each removes its folder (and, where
there is one, its git worktree) in a `finally`, so a normal exit or exception is fine. A run killed with SIGKILL,
a closed terminal or a machine sleep/reboot skips the `finally` and leaves the folder, and for three of them a
registered git worktree, behind for good. Nothing ever sweeps them.

Sites (all in this repo):

| Prefix | File:line | Worktree? |
|---|---|---|
| `flow3-merge-` | `scripts/flow3/provider.py:444` (`merge_pr`, local provider; a clone, not a worktree) | no |
| `flow3-main-check-` | `scripts/flow3/mainsweep.py:391` (`_check_tip`) | yes, `<tmp>/tip` |
| `flow3-doctor-` | `scripts/flow3/repoconfig.py:997` (`doctor`) | yes, `<tmp>/base` |
| `flow3-testscheck-` | `scripts/flow3/repoconfig.py:1147` (`check_tests_command`) | yes |

## Design

Add one small module `scripts/flow3/tempdirs.py`:

- `make(prefix: str) -> Path`: `mkdtemp(prefix=prefix)`, then write `<tmp>/.flow3-owner.json` with
  `{"pid": os.getpid(), "started": <process start marker>, "created": <utc iso>}`. Use the same
  pid-liveness helper flow3 already has if one exists (grep `scripts/flow3/` for `os.kill(pid, 0)` /
  `pid_alive` / process start time and reuse it); otherwise `os.kill(pid, 0)` with `ProcessLookupError` →
  dead, `PermissionError` → alive.
- `sweep(prefix: str, repo_root: Optional[Path] = None, min_age_secs: int = 600) -> List[Path]`: for every
  directory in `tempfile.gettempdir()` whose name starts with `prefix`:
  - skip it if its owner file names a live pid (and, where recorded, the same start marker, so pid reuse
    does not keep a dead folder forever);
  - skip it if it has no owner file and is younger than `min_age_secs` (folders made by an older flow3 or by
    a run that died before writing the marker are swept only once they are clearly stale);
  - otherwise, when `repo_root` is given, remove any worktree of `repo_root` that lives under it with
    `gitops.remove_worktree` (errors swallowed), then `shutil.rmtree(..., ignore_errors=True)`.
  - After the loop, when `repo_root` is given and anything was removed, run `git worktree prune` in
    `repo_root` (`check=False`).
  - Returns the removed paths. Never raises on filesystem or git errors.
- Each of the four sites calls `tempdirs.sweep(<its prefix>, repo_root)` (provider: no repo_root) and then
  `tempdirs.make(<its prefix>)` instead of `tempfile.mkdtemp`. The existing `finally` cleanup stays as is.

Keep it boring: no new config, no background process, no locking. A sweep only touches folders with the
exact flow3 prefixes in the system temp dir.

## Tests

New suite `tests/test_flow3_tempdirs.py` (must `import _test_harness` first, like every suite). Point
`tempfile.tempdir` at a per-test temp dir so nothing real is touched. Cases:

1. A folder with an owner file naming a dead pid (spawn and reap a `python3 -c pass` child to get one) is
   removed.
2. A folder whose owner is the current process is kept.
3. A folder with no owner file is kept when fresh and removed when its mtime is set older than
   `min_age_secs`.
4. A folder with a different prefix is never touched.
5. With a real git repo (`git init`, one commit) and a dead-owner folder holding a `git worktree add
   --detach` worktree, the sweep removes the folder and `git worktree list` no longer shows it.
6. `make()` writes a parseable owner file with the current pid.

One wiring test per site is enough as a grep-level check: assert `tempfile.mkdtemp` no longer appears in
`provider.py`, `mainsweep.py` and `repoconfig.py` (each uses `tempdirs.make`). Existing suites
`test_flow3_provider.py`, `test_flow3_mainsweep.py`, `test_flow3_repoconfig.py` and
`test_flow3_doctor_check_limit.py` must still pass.

## Checks

`ruff check .`, `python3 -m mypy` (add nothing to `mypy.ini`; `scripts/flow3/` is already listed), and the
suites above. Then the minimum check.

## Commit

`fix(flow3): sweep throwaway temp folders and worktrees left by killed runs (#919)`

Closes #919.
