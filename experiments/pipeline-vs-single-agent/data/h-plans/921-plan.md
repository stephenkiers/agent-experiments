# #921 freshen: rebase onto the captured onto_sha, not the moving origin/<base> ref

## Problem

`scripts/workflow/freshen.py` captures `onto_sha = rev-parse origin/<base>` (about line 545), writes the
lease record, then runs `git rebase --autostash origin/<base>` (about line 557), which resolves the ref
again. Remote-tracking refs are shared across worktrees, so a fetch from another session in between moves
the target. If the rebase then conflicts or times out, `_marker_is_ours` (line 260; the `onto` check at
line 271) sees `onto != onto_sha` and does not abort, leaving the worktree mid-rebase with its
autostash held.

## Change

1. In `freshen.py`, run `git rebase --autostash <onto_sha>` instead of `origin/<base>`. `origin/<base>`
   stays only in user-facing text (reasons, messages). Search the file for any other place that resolves
   `origin/{base}` after `onto_sha` is captured in the same run and use `onto_sha` there too; do not
   change the earlier staleness checks that run before capture.
2. No change to `_marker_is_ours` or the lease record format.

## Tests

In `tests/test_workflow_freshen.py`, using its helpers (`make_repo`, `advance_base`, `commit`, `head`,
`rebase_in_progress`, `stashes`, the `@case` decorator), add one case:

- Build a repo where the feature branch will conflict with the base. Make the ref move between capture
  and rebase: wrap or monkeypatch the git runner used by `freshen` so that, right after the
  `rev-parse origin/<base>` call returns, `origin/<base>` is advanced to a new commit (as a concurrent
  fetch would). Run freshen.
- Assert: the rebase targeted the captured sha (the run ends in its conflict path, then the worktree is
  not mid-rebase: `rebase_in_progress` is false, HEAD is the pre-run HEAD, and no autostash entry is left
  behind).
- If the existing suite drives freshen only through the CLI subprocess, call the module function in
  process for this case instead; keep it to one focused test (about 40 lines).

The test must fail on the current code (rebase onto the moved ref leaves the worktree mid-rebase) and pass
after the fix; check both.

## Verification

- `python3 tests/test_workflow_freshen.py`, `python3 tests/test_workflow_freshen_review.py` and
  `python3 tests/test_610_shipit_freshen_docs.py` pass.
- `ruff check scripts/workflow/freshen.py tests/test_workflow_freshen.py` and `python3 -m mypy` clean.
- The repo check (via the provided check command) passes.

## Commit

One commit: `fix(freshen): rebase onto the captured onto_sha so a concurrent fetch cannot strand the rebase (#921)`.
