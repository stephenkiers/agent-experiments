# #955 search-claude: validate SEARCH_CLAUDE_LIMIT

## Problem

`scripts/search-claude.sh:21` reads `LIMIT="${SEARCH_CLAUDE_LIMIT:-10}"` without validation. The value is
passed to `scripts/search-claude-worker.sh` (used by `grep -m`, whose stderr is discarded) and to
`head -n "$LIMIT"` at line 190. A non-numeric or zero value makes every search return nothing with
exit 0, so the caller cannot tell a bad setting from no matches.

## Change

1. In `scripts/search-claude.sh`, after the argument loop and the query check (around line 63, before
   the projects-directory check), validate `LIMIT` the same way `--days` is validated at lines 43-47:
   if it does not match `^[0-9]+$` or equals 0, print
   `error: SEARCH_CLAUDE_LIMIT must be a positive integer` to stderr and `exit 1`.
   An unset or empty variable still means the default 10 (empty `SEARCH_CLAUDE_LIMIT=""` resolves to
   10 through `:-`; keep that).
2. Update the header comment at line 11 to say the value must be a positive integer.
3. No change to `search-claude-worker.sh`.

## Tests

In `tests/test_search_claude.py`, next to the existing `--days` cases (Test 7 / Test 8 pattern, run for
each interpreter in the loop), add cases using the existing fixture root:

- `SEARCH_CLAUDE_LIMIT=abc` -> exit code 1, stderr contains `SEARCH_CLAUDE_LIMIT must be a positive integer`, stdout empty.
- `SEARCH_CLAUDE_LIMIT=0` -> exit code 1, same message.
- `SEARCH_CLAUDE_LIMIT=-3` -> exit code 1.
- `SEARCH_CLAUDE_LIMIT=1` with a query that matches more than one fixture session -> exit 0 and exactly
  one record line.

Keep the additions small (about 30 lines); do not restructure the file.

## Verification

- `python3 tests/test_search_claude.py` and `python3 tests/test_search_claude_948.py` pass.
- `shellcheck scripts/search-claude.sh` is clean.
- The repo check (`just check-minimum` via the provided check command) passes.

## Commit

One commit: `fix(search-claude): reject a non-numeric or zero SEARCH_CLAUDE_LIMIT (#955)`.
