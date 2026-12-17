# Method

The protocol, rubric and hypotheses were written before the first run and are kept as written in
`data/PROTOCOL.md`, `data/RUBRIC.md` and `data/HYPOTHESES.md`. This page describes what was actually
done, including where it departed from them.

## The question

The owner's framing, from `HYPOTHESES.md`: "we've been applying our sledgehammer to too many things
that need a finishing nail." Small tickets might need one light builder; the expert panels might earn
their cost only on larger work.

## Who did what

- **The owner** chose the tickets, answered every judgment card F raised, and decided every merge.
- **The orchestrating session** (Claude, Opus) wrote the plans for C and H, started the arms, answered
  only mechanical cards (retry a transient failure, confirm a passing check), wrote the judge briefs,
  kept the labels, read the verdicts, and logged everything in `ab.jsonl`.
- **Build agents** (the arms) built the code.
- **Judge agents** (Opus) compared the builds blind.

## The arms and their settings

### C: the cowboy

- `/cowboy-coder` in claude-helpers. One unattended agent, model alias `opus`, permissions bypassed,
  no sandbox, in its own git worktree. It commits locally and writes a report. It cannot push or open
  a PR.
- Input: a plan file written by the orchestrating session from the issue, checked with `plan-check`.
  In round 1 the plans are in `data/h-plans/` (C and H used the same file). In round 0, C could not
  read the issue itself (the `gh issue view` call was denied) and worked from the plan alone.
- C has no way to ask the owner anything.
- Plans for C were written from the issue as it stood at the start. On medium tickets this was
  before F's cards had been answered, so C never had the owner's answers. This is the main confound
  (see [CONFOUNDS.md](CONFOUNDS.md)).

### H: the Haiku pipeline (round 1 only)

- `data/scripts/h_arm.sh <issue> <plan file> <base sha>` runs `/implement-with-haiku` headless
  (`claude -p ... --model sonnet --permission-mode bypassPermissions`).
- It runs in its own local clone, with the push URL blocked and the GitHub tokens replaced by dummies.
- It was told to run the full pipeline whatever the plan's size, and, because no person was
  available, to take the recommended option wherever the command would ask and to list those choices.
- Models, from each run's own cost record: the Sonnet coordinator took 73% to 98% of the spend. Build
  units ran on Haiku 4.5, with a few small Haiku 5.5 calls.

| Ticket | Sonnet coordinator | Haiku 4.5 | Haiku 5.5 | Total |
|---|---|---|---|---|
| #955 | $2.66 | $0.21 | $0.04 | $2.91 |
| #921 | $3.15 | none recorded | $0.08 | $3.22 |
| #919 | $4.47 | $1.67 | $0.02 | $6.16 |
| #942 | $4.02 | $0.36 | $0.10 | $4.49 |

### F: flow3

- `python3 -m scripts.flow3 run <issue> --detach` in claude-helpers (design in `docs/v3/`).
- F plans from the issue itself. It does not get the orchestrator's plan file.
- Its stages are plan (an expert panel, Contrarian Carl, synthesis, an optional split card), spec
  tests, implement (Haiku units), review rounds (a reviewer panel, verifier, Carl, triage), fix, and a
  merge gate. Each judgment question becomes a card that parks the ticket until the owner answers.
- The model for each role is set per role. In the version current at the end of the experiment:
  - Opus: plan synthesis, plan split, Carl (plan and review) and triage.
  - Sonnet: the plan experts, reviewers, verifier, spec-test author and judge.
  - Haiku: implementer, fixer and scouts.
- The role map is in `scripts/flow3/config.py`. flow3 changed during the experiment (about 28
  commits), so earlier runs may have used a slightly different map.
- The owner approved up to twice the usual budget for F in round 1.
- In round 2 the repo's flow3 base had to be switched by hand to the feature branch, and the
  orchestrating session gave F outside help several times (logged as `outside_help` rows in
  `data/ab-round2-aliased.jsonl`).

## Rounds

- **Round 0 (pilot), 2026-12-11.** One ticket, claude-helpers #1053, C against F. Three build agents
  and one flow3 run shared a check queue limited to one check at a time.
- **Round 1, 2026-12-11 to 12-12.** Four claude-helpers tickets: two small (#955, #921) and two medium
  (#919, #942). All three arms ran per ticket from the same base commit and were started together,
  so they shared the check-queue load. One ticket's trio ran at a time.
- **Round 2, 2026-12-14 to 12-16.** Two medium tickets in private app A (A-1, A-2), C against F. Four
  agents ran at once, with a check-queue limit of 1. F split A-2 at its plan-split card into A-3 and
  A-4, and later split A-4 again into A-5 (code) and A-6 (docs). The comparison became C's single
  build of A-2 against F's A-3, A-5 and A-6 together.

Size labels are the orchestrator's reading of the ticket. The draft definition written after round 1
(in `data/ROUND1-REPORT.md`):
- **Small:** at most 3 units, all behaviour decided, files named, no open questions.
- **Medium:** 4 to 9 units, or any open product choice.
- **Large:** 10 or more units, or a plan-split card.

## Judging

- **Judges.** Each judge was an Opus agent given the issue, the rubric and the diffs, labelled X, Y
  (and Z in round 1) with no arm names. The letter mapping was saved to a label file before judging
  (`data/judging/`). The record does not show a random draw for the letters: the orchestrating
  session assigned them.
- **Rubric v1** (`data/RUBRIC.md`) has five pass/fail gates and eight rows scored 0 to 3:
  - G1 acceptance, G2 correctness, G3 safety rule, G4 checks pass, G5 constraints.
  - S1 to S4 are specific to #1053 (duplicate recall, false-merge risk, verifier semantics, gate and
    record).
  - S5 to S8 are general: simplicity, test value, test cost, maintainability.
  - The verdict gives a winner, whether to merge as is, the best idea in the loser, and confidence.
- **Variations:**
  - Rounds 0 and 1 used two judges per ticket. Round 2 used one judge per comparison.
  - A-1 was scored on correctness, completeness and maintainability out of 10, not on rubric v1.
  - The A-2 code round used rubric v1 without S1 to S4.
  - The A-2 docs round used a docs rubric: D1 accuracy, D2 coverage, D3 placement, D4 readability.
  - Round 2 judges read the diffs statically and did not run the checks. G4 is "not run" there, and
    the orchestrator ran the full check separately.
- **Unblinding.** The orchestrator opened the label file only after a verdict was in. When the two
  judges disagreed (#942), the orchestrator decided, using the condition the dissenting judge had
  written itself: F wins if its red suites are test-only fixes. Those suites were checked in F's
  worktree and found to be fixture bugs.
- **After a pair.** Only the winner went forward to a PR, and the owner decided the merge. Ideas the
  judges named in the loser were ported into the winner by a cowboy agent, and those port commits
  were priced separately (for example $1.62 on #942). Every flow3 stop or card that flow3 should
  have handled itself was filed as a flow3 ticket.

## Timing

- **C and H:** wall time from the arm's start row to its done row. Both run unattended, so wall time
  is their active time.
- **F, active minutes:** from flow3's own stage records: the sum of stage intervals, excluding time
  parked on a card.
- **F, person wait:** the time F sat parked waiting for the owner to answer. **At the owner's
  direction, person wait is excluded from every time comparison**, because it measures the owner's
  schedule, not flow3's speed. It is reported separately in every table.
- **Owner minutes were not timed.** The protocol asked for them; only card counts exist. Hypothesis
  H7 is therefore judged on cards, not minutes.
- **Plan writing for C and H was not timed or priced**, although the protocol said the orchestrator's
  planning time counts against C. This favours C and H.

## Cost

- **C:** `data/scripts/transcript_cost.py <worktree> --since <start>`, which prices every session
  transcript in C's worktree at list prices. It covers the build agent and any cowboy fix or port
  sessions in that worktree, but not the orchestrator's plan writing.
- **H:** `total_cost_usd` from the headless run's result record.
- **F:**
  - Round 1: from `flow3 status --json`.
  - Round 2: from `flow3 ticket-costs --json` at merge. This includes any send-back round, but not the
    outside help the orchestrating session gave.
- **Judges and the orchestrating session were not priced** in any round.

## Cards

A card is a question flow3 parks for a person. The orchestrator answered only mechanical ones;
everything else went to the owner as a numbered question. `data/cards.md` lists every card. C and H
raised none: C cannot ask, and H was told to take the recommended option.

## Other measures

- **Test quality (round 1).** Each arm's tests were run against its own source, against the other
  arms' source, and against its own source with the fix reverted (`data/round1/test-quality.md`).
- **Review-round effectiveness (round 1).** For each F review round, a Sonnet reader counted
  findings, duplicates, cards and "major" findings, from flow3's records
  (`data/round1/ab-rounds.md`). The reader knew which flow it was reading.
- **Surveys.** Two read-only surveys of 20 other recent flow3 runs (`data/round1/surveys-aliased.md`).
- **Escapes after merge** were in the protocol but were not measured. Too little time has passed.
