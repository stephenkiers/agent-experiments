# Pipeline against single agent, on real tickets

This is a side experiment, outside the planning bench. The bench uses one invented product and a
simulated client. This experiment used real tickets in real repositories, built for real, and asked
a different question: **for a ticket of a given size, which way of building it is worth its cost?**

It was run from 2026-12-11 to 2026-12-16. Everything is reported here, including what went wrong.
The numbers are small (7 judged tickets), so read the results as direction, not proof.

## The arms

- **C, the cowboy.** One unattended Opus agent builds from a written plan in its own worktree and
  commits locally. It asks no questions. It is the `/cowboy-coder` command in
  the public claude-helpers repository (`commands/cowboy-coder.md`).
- **F, flow3.** A multi-stage pipeline in the same repo (`docs/v3/`). It plans the ticket itself with
  an expert panel, writes spec tests, builds with Haiku units, reviews with a panel, fixes, and
  stops at a merge gate. Every judgment question goes to the owner as a card.
- **H, the Haiku pipeline.** `/implement-with-haiku` run headless from the same plan as C: a Sonnet
  coordinator, Haiku build units, then spec-blind tests, an adversary and cleanup rounds. Used in
  round 1 only.

## What was run

| Round | Repo | Tickets | Arms | Judges |
|---|---|---|---|---|
| 0, pilot | claude-helpers (public) | #1053 | C, F | 2 Opus, blind |
| 1 | claude-helpers (public) | #955, #921 (small); #919, #942 (medium) | C, H, F | 2 Opus per ticket, blind |
| 2 | private app A | A-1, A-2 (both medium) | C, F | 1 Opus per comparison, blind |

## Headline

> On small, fully specified tickets one unattended Opus agent won every judged pair at a fraction of
> the cost; on medium tickets with open decisions the pipeline won all four, but it alone received the
> owner's answers, so the round cannot say whether the process or the answers won.

In numbers:

- **Small tickets (3 of 3 to C).** #1053, #955 and #921 went to C, with every judge agreeing (6 of 6
  verdicts). C cost $3.23, $0.75 and $0.86. F cost $31.15, $2.80 and $7.21. H cost $2.91 and $3.22.
- **Medium tickets (4 of 4 to F).** #919, #942, A-1 and A-2 went to F (6 of 7 judge verdicts; the
  seventh picked C only because 3 of F's test suites were red, and said F wins if those were
  test-only fixes, which they were). C cost $1.29, $2.40, $4.86 and $4.58. F cost $37.20, $41.75,
  $65.47 and $103.63.
- **H won nothing.** It was slower and dearer than C on every ticket and never caught a defect C missed.
- **Over all seven pairs** C cost $17.97 and F $289.21, about 16 times as much.
- On every medium ticket, F's win rested at least partly on behaviour the owner settled through its
  cards. C and H built from plans written before those answers existed.

## Conclusions

1. **Send small, fully specified tickets to one good agent.** This held on every small ticket, by
   every judge, at about a quarter or less of the next-cheapest arm's cost and about 3 to 6 times
   faster than the next-fastest arm in active minutes. The pipeline added test volume and process but no win.
2. **A headless pipeline of cheap builders is not worth running as a builder.** H lost every pair
   on cost and time, and its extra test rounds caught nothing C missed (H2 refuted).
3. **On medium tickets, the owner's decisions were the deciding factor, and this experiment cannot
   tell how much the pipeline's review added on top.** F won all four. In each, judges cited
   behaviour that only the owner's answers settled. In #942, A-1 and A-2 they also cited real
   correctness or completeness defects in C that F's review rounds had caught. The clean test, round
   1b, gives C the same answered plan (see [NEXT.md](NEXT.md)).
4. **The pipeline is expensive in the owner's time as well as in money.** F parked for the owner
   0.4 to 616 minutes per ticket, asked from 1 card on the smallest ticket to 17 owner cards on one
   A-2 child, and asked several questions twice. Most of its money went to planning and review rounds, not to writing code (code cost $0.15
   to $2.24 per round-1 ticket).
5. **The pipeline's own gate was not trustworthy.** F reported "ready" with red tests on #1053, #942
   and A-1, and on one A-2 child twice. Each case was caught only because the experiment ran the full
   check separately.

## How far to trust it

Seven tickets, one build per arm, two repositories, one owner. Judges were all Opus, and C is Opus.
The arms did not get the same input on medium tickets, the bases were not identical in round 2, and
flow3 itself changed during the experiment. [CONFOUNDS.md](CONFOUNDS.md) lists every known problem.
Owner minutes were never timed; only cards were counted.

## How to read this folder

| File | What it holds |
|---|---|
| [METHOD.md](METHOD.md) | Protocol, arms and their settings, models, judging, blinding and unblinding, timing and cost rules. |
| [RESULTS.md](RESULTS.md) | Every pair: winner, per-judge verdicts, cost, active and parked time, cards, size, hypotheses. |
| [CONFOUNDS.md](CONFOUNDS.md) | Every known confounder and limitation. |
| [SIDE-STUDIES.md](SIDE-STUDIES.md) | Size against findings over 719 reviews, two small pilots, and links to the builder-model and client-style results already in this repo. |
| [NEXT.md](NEXT.md) | Outstanding questions and next steps, including round 1b. |
| `data/` | The records the numbers come from (see below). |

`data/` holds:

- `PROTOCOL.md`, `RUBRIC.md`, `HYPOTHESES.md` and `ROUND1-REPORT.md` as written during the experiment.
- `ab-round0-1.jsonl`, the raw event log for rounds 0 and 1.
- `ab-round2-aliased.jsonl`, round 2 rewritten with aliases.
- `cards.md`, every card and who answered it.
- `judging/`: label files, and aliased summaries of the private-app judge reports.
- `round1/`: review-round effectiveness, test quality, and the 20-run surveys.
- `h-plans/`, the plan files C and H built from in round 1.
- `scripts/`, the H runner and the transcript cost script.
- `size-vs-findings/` and `side-pilots.md`.

Private repositories are aliased: "private app A" and "private repo B, C, D...". Their tickets are
renumbered A-1, A-2 and so on, and their patches and raw judge reports are not published.
claude-helpers is public, so its ticket numbers are kept.
