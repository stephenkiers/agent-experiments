# N7: after a weak build of a larger product, does a review with the record recover more than a blind one?

Spec: `queue/tests/090-N7.md`. Harness: `harness/ch2/n7.py`. Run folders: `runs/N7/`.

## Predictions (copied unchanged from the spec, committed before the first run)

Made 2026-12-17, before any run.

1. The Haiku builds fail on average at least 5 of 96.
2. `record` recovers more checks than `blind`.
3. `blind` recovers under a quarter of the failures.
4. No arm breaks more than 2 checks on average.

## Departures, readings and set-up, recorded before the first paid call

These are the runner's. The spec leaves several points open.

- **Who fixes.** The arm table says "the builder model fixes them", so the fixer in `blind` and `record` is
  Haiku. The `models` line ("sonnet reviewer and fixer") is read as the Sonnet fixer of arm `fix`.
- **The Haiku fixer has the record.** It is a new session in a copy of the build, which holds
  `DECISIONS.md` as the builder had it. It is told about the record, the same way in both review arms. So
  `blind` means a blind reviewer, not a blind pipeline: the fixer can turn down a finding that goes
  against the record.
- **The reviewer** is a sandboxed Sonnet session in a folder with only the code, the templates and the
  request and contract files (arm `record`: plus `DECISIONS.md`). No git history, no builder's notes. The
  two prompts differ by the one sentence about the record. Code comments that cite the record stay in.
- **Arm `fix`** uses `n6.py`'s prompt, with `BASE-CONTRACT.md` and `BASE-NOTES.md` named too.
- **The record** is stage2's `ceiling` record for `all3`, less two paragraphs headed "What the tests cannot
  see". stage2 means to drop such text but only matched `#` headings. Earlier `all3` ceiling builds saw
  them; N7 compares only its own builds.
- **Request wording:** `REQUEST.1.md` (the same text as `REQUEST.md`), as `ticket_size.py` does.
- **Session limits:** build $5, review $3, the Haiku fix $3, arm `fix` $6.
- **Order:** builds, then `blind` and `record`, then `fix` (the arm to drop first).
- `REVIEW.md` is removed before scoring and judging. An Opus judge reads each build and each arm result.
- The fixed check files and the `all3` reference on `main` are identical to branch `ticket-size` (a7996e9).
- Free checks: `test_harness.py` 7 of 7, `test_n7.py` 2 of 2 (stubs, scratch ledger), `all3` variants
  14 of 14, the `all3` reference passes 50 of 50 domain and 46 of 46 sign-up checks.
