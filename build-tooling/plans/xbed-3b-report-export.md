# flow3 experiment bed, wave 3b: answered-card export, A/B report, run-it-yourself guide

Epic tickets E9 and E13 (`~/.claude/plans/flow3-pluggable-stages.md`). Builds on waves 1 and 2 (on this branch):
flow state `arm`, `config_sha256`, `stage_modules`, `skip`, `stage_options`; `model_ids` on call events;
`<flow dir>/regrade.json`; flow data `tests_after`, `implement_single` (and `plan_askers` if present).
All of these may be missing on older flows; the report must show "-" and never crash.

## Context

- `scripts/flow3/state.py` — FlowDir, events (`events.jsonl` or similar), data.
- `scripts/flow3/cli.py` — subcommand pattern; `cmd_status` for how flows are listed.
- `scripts/flow3/questions.py`, `inbox.py` — where cards and answers are stored.
- `scripts/flow3/ticket_metrics.py` — existing per-ticket metrics (cost, time, cards): reuse it.
- `scripts/flow3/steps/review*.py` — where findings and needs-you items are stored.

## Implementation steps

1. **Card export.** `python3 -m scripts.flow3 cards export [--repo <owner/name>] [--since YYYY-MM-DD] --out <path>`:
   JSONL, one row per answered card: repo, issue, arm, stage, question id, ticket title, ticket body (first 4000
   chars), question text, options (label, description), recommended option, the owner's answer (picked option
   label and any free text), answer kind (`picked_recommended` / `picked_other` / `free_text` / `corrected`),
   answered_at. Refuse `--out` inside any git repo that has a remote (`git -C <dir> remote` non-empty):
   these answers are private. Write atomically.
2. **A/B report.** `python3 -m scripts.flow3 ab <repo> <issue> [--arms a,b,...] [--json]` (no `--arms` = every
   arm of the issue plus the plain flow if any). One column per arm, rows:
   - config sha, stage → module map (only non-default entries), skip, stage_options (non-default only)
   - exact model IDs by role
   - status / outcome, wall time, total cost, cost by stage
   - owner cards: count, minutes waiting on the owner, answers that changed the recommendation
   - plan: questions asked, guesses corrected and names changed (from `plan_askers` data when present)
   - implement: module, passes, correction pass changes
   - tests: tests_after kept / dropped hollow / dropped failing / edits reverted; spec_tests files
   - review: findings by original severity and by regraded severity (from regrade.json when present, else
     "not regraded — run `regrade`"), needs-you items split into intent/scope vs code (use the item's category
     field if one exists; otherwise a keyword rule: intent, scope, requirement, should we, product → intent),
     review rounds, fix rounds
   - check: last fast/full result
   `--json` prints the same as JSON for scripts.
3. **Guide.** `docs/experiments/README.md` (new): how to run an experiment on your own repo with flow3. Steps:
   pick a ticket; write two overlay files (show three worked overlays: Nick/Carl/Steve seating, tests after
   instead of first, single implementer); start each arm with
   `run <repo> <issue> --config <file> --arm <label>` sharing a base; answer cards; run `regrade` per arm;
   run `ab`; pick the winner by hand. Note that arms never merge. Say to use a repo with real architecture
   decision records for the North Star experiments. No private project names anywhere.
4. Link the guide from `docs/v3/USING.md` "Running experiments".

## Tests

New suite `tests/test_flow3_ab_report.py` (import `_test_harness` first): two synthetic arm flow dirs built by
the state API; report columns and rows; missing data shows "-"; `--json` shape; export rows and answer kinds;
export refuses a path inside a repo with a remote.

## Verification

Run the check command in your instructions (minimum check) until green. Not the full suite.

## Done when

`cards export` writes private JSONL of answered cards, and `ab` compares arms of one ticket on cost, owner
effort, plan corrections, tests and review findings.

## Open questions

None
