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

Added during the run (the runner's):

- **Shared temp folder.** The sandbox gives sessions that run at the same time one `$TMPDIR`. The builders of
  builds 2 and 3 both wrote scratch scripts in `$TMPDIR/smoke`, and build 3 wrote over a file of the same name
  there (`smoke.py`). Their session records show neither running or reading a script the other wrote, but the
  folder was open to both. No blind reviewer command names `DECISIONS.md`.
- Some sessions were refused a read or write outside their folder (`permission_denials` in `sessions/*.json`).

## Result

**No pass recovered much, and the record made no difference that can be told from noise.** Three Haiku builds
failed 14 of 288 checks between them. `fix` got 2 back, `blind` 1, `record` 2.

Builds passed 86, 94 and 94 of 96 (mean 91.3). All 46 sign-up checks passed in every run of every arm.
All failures are in the 50 domain checks. Three builds, one run of each arm on each.

| | build (start) | `fix` | `blind` | `record` |
|---|---|---|---|---|
| Passed of 96, builds 1 / 2 / 3 | 86 / 94 / 94 | 86 / 96 / 94 | 86 / 95 / 93 | 86 / 94 / 96 |
| Recovered, total of 14 | | 2 | 1 | 2 |
| Newly broken, total | | 0 | 1 | 0 |
| Judge, four scores summed (of 20), mean | 13.7 | 14.0 | 14.7 | 12.7 |
| Lines added / removed, mean | | 173 / 61 | 199 / 40 | 171 / 43 |
| Session cost per run, mean (no judge) | $1.06 | $0.80 | $0.83 | $0.94 |
| of which the reviewer | | | $0.53 | $0.65 |
| Session wall time, mean | 901 s | 192 s | 423 s | 427 s |
| Review length, mean words | | | 1,039 | 1,076 |

The record that the fix sessions and the `record` reviewer read is 3,786 words.

Judge by run (builds 1 / 2 / 3): build 11 / 15 / 15, `fix` 14 / 13 / 15, `blind` 14 / 15 / 15, `record`
10 / 14 / 14.

Recovered: `fix` got K9 and M8 (build 2). `blind` got K9 (build 2) and broke K7 (build 3). `record` got M7 and M9
(build 3). Nothing was recovered in build 1 by any arm.

Money: $16.13 of $30, all in the ledger under `N7` (builds $4.56, `fix` $3.66, `blind` $3.77, `record` $4.13,
judge included). No session stopped at a limit. No infrastructure failures and no flipping checks. No run stream
holds a `rate_limit_event`. About 65 minutes from start to end. Claude Code 2.1.353; the models that answered were
`claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`.

## Predictions

1. The Haiku builds fail on average at least 5 of 96. **Wrong:** 4.7 (10, 2 and 2).
2. `record` recovers more checks than `blind`. **Held, by one check** (2 against 1). That is inside the noise.
3. `blind` recovers under a quarter of the failures. **Held:** 1 of 14.
4. No arm breaks more than 2 checks on average. **Held:** 0, 0.3 and 0.

The stop rule (builds fail 2 or fewer on average) did not apply. All three arms ran; none was dropped.

## Looked at after seeing the results

Build 1 holds 10 of the 14 failures. Seven of its ten (K1, K3, K6, K7, K8, KD2, X4) are a bunkmate request
answered 409: the build refuses a request from a member who is not on the trip. The checks ask before signing
up. The contract gives the caller as `member`, and the record does not say when a request may be made. So this
may be partly a gap in the record rather than only a defect. Neither review of build 1 reported the refusal as
a fault (the blind one states sign-up first as how it works), and no arm changed the outcome. Without those
seven, the builds fail 7 of 288, or 2.3 each, just above the stop rule. Nothing was rerun or rescored.

## Limits

- Three builds, one run per arm on each. The arms differ by one check, under the 2 the rules treat as noise.
- One fault in one build is half of all failures. The arms had little else to find: two builds failed 2 each.
- `fix` differs from the review arms in two ways: who fixes (Sonnet against Haiku) and how.
- The Haiku fixer had the record in both review arms. `blind` is a blind reviewer only.
- Code comments that cite the record stayed in the blind reviewer's copy.
- "The review found it" was not measured. Only what the checks see after the fix was.
- One product (`all3`), one builder, one reviewer model. Says nothing about review after a Sonnet build.
