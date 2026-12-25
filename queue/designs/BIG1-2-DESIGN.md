# BIG1-2 design (draft): a tougher test of one long session against many short ones

**Status: owner accepted every default in section 3 on 2026-12-24. The setup and probe phase is spec `BIG2` (cap $250). The counted run is `BIG2R`, held.**
Written 2026-12-24 after `BIG1` (`CHAPTER-2-RUN-16.md`). Predictions are left blank on purpose; they
are written by the owner's session and committed before any counted run (rule 1).

## 1. What BIG1 left us with

BIG1 ran six cells, one build each, on a 30-change backlog. Every cell passed 86 to 90 of 90 new
checks and 96 of 96 earlier checks. Every gap was 4 or less against a noise line of about 5.

Why it could not discriminate, in order of weight:

1. **Ceiling.** `good`/`one` scored 90 of 90. An arm cannot beat a perfect score, so the test could
   only show `fine` losing, and it lost by 3 at most.
2. **The `bad` tree did not bite.** It judged 6.33 of 20 lower and had more copied blocks, but behaved
   the same, and the builds passed all 96 earlier checks on it. The mess made the code uglier to
   read and no harder to change correctly with these tickets.
3. **The tickets were local.** Most changes touched one area and came with their own checks. Little
   depended on remembering something from many tickets back, which is the one thing a long session
   might do better or worse than a fresh one.
4. **One build per cell, one score per build.** A single end-of-run number carries all the noise of
   the whole build.
5. **Window pressure was mild.** At 180,000 `one` compacted three times and was fine. At
   1,000,000 it never compacted. Nothing was ever too big to hold.

The only signal that looked like a real effect: a rounding rule set at ticket 5 (checked by `T21b`)
was missed by every `fine` build and by `bad`/`one` at 180,000, and kept by the other three `one`
sessions. That is a long-range rule, and it is a hint, not a measurement. The new design is built
around producing more of that kind of ticket on purpose.

## 2. The question

BIG1 asked: does one-ticket-per-session land closer than one long session? The answer at that size
is "no better, about 1.4 times the cost".

BIG1-2 should ask what BIG1 could not: **at what job size, and on what kind of work, does a long
session start to lose against fresh ones, and does a bad tree move that point?** The honest result
may again be "it never does". The design must make that a result the data can support, not a result
of a ceiling.

## 3. Questions for the owner (answer before the spec is written)

Each has a recommended default. Answers go in this file.

1. **What decision does this inform?** (a) The default way the bench and claude-helpers cut a backlog
   into sessions; (b) a size limit above which to split; (c) whether the codebase's state changes
   either. *Default: (b), with (c) as the second axis.*
2. **Which axis is "ticket size"?** BIG1 varied the session (all tickets in one, or one ticket each).
   TS1 and TS2 varied the ticket (one vague ticket for three domains against three tickets). They
   are different tests that share a name. *Default: keep session cut as the axis; leave ticket
   vagueness to a separate test.*
3. **Job size.** BIG1's job added about 2,300 lines in 30 changes. Do you want to reach the "ten
   times larger" job BIG0 was asked about (tens of thousands of lines, or 100 or more changes)?
   That is a different cost class (section 8). *Default: 90 changes, about three times BIG1, and say
   plainly that it is not ten times.*
4. **How much room above the baseline?** Set the bar for "not at the ceiling". *Default: the
   baseline `good`/`one` build must pass at most 80% of its checks in the probe (section 6), or the
   backlog is made harder before any counted run.*
5. **Repeats.** One build per cell cannot show a gap. *Default: three builds per cell for the
   counted run, after a one-build probe.*
6. **Middle sizes.** BIG1 left out sessions of several tickets each (say five or ten). If the two
   ends still do not differ, the middle will not either; if they do, the middle is where the answer
   to question 1 lives. *Default: include one middle arm (ten tickets per session) once the ends
   are known to differ, not before.*
7. **Windows.** Pin 180,000 and 1,000,000 again? At 90 changes a `one` session will compact many
   times at 180,000 and probably two or three times at 1,000,000. *Default: both, as in BIG1.*
8. **Builder model.** Sonnet again (comparable to BIG1), or add Opus as a late question? Opus arms
   need your approval and are about three times the price. *Default: Sonnet only.*
9. **Per-ticket commits in `one`.** Asking the long session to commit after each ticket costs nothing
   and lets every build be scored 90 times instead of once (section 5). It changes the prompt a
   little. *Default: yes, in both arms, same instruction.*
10. **Money.** The setup is most of the cost (BIG1P was $50.52). Give a cap for design and setup,
    one for the probe, one for the counted run. *Default: set them after section 8 is checked.*
11. **Reuse the BIG1 product?** Building on the same sign-up service saves setup and lets results
    compare, but the `good` tree and its checks are now known to be too easy. *Default: reuse the
    product and tree, replace and extend the backlog and checks.*

## 4. Guidance for the instrument: what makes it more revealing

Every item is a requirement for the backlog, the checks or the trees. Each ties back to a reason in
section 1.

### 4.1 Headroom (fixes the ceiling)

- Harder tickets overall: more rules per ticket, more edge cases in the checks, rules that interact.
- The probe (section 6) is a gate. If the baseline cell is above the bar, harden the backlog and
  probe again. Do not run counted builds against a ceiling.
- Report the share of checks passed by *no* cell. Checks nobody passes carry no information about
  the arms; checks everybody passes carry none either. Aim for a spread of difficulty, so most of the
  signal comes from checks that some builds pass and some fail.

### 4.2 Long-range dependence (fixes "the tickets were local")

Make a large share of tickets depend on something stated or built much earlier. Four kinds, each with
a named quota in the spec:

| Kind | What the ticket does | What it tests |
|---|---|---|
| **Standing rule** | Ticket k states a rule (rounding, a limit, a naming form). Later tickets create new places the rule applies, without repeating it. | Whether the rule survives 20 or 60 tickets, as the rounding rule did. |
| **Reversal** | Ticket k replaces a rule from ticket j much earlier. The old rule is in code, tests and one comment. | Whether the old rule is found everywhere, or only where it is remembered. |
| **Ripple** | Ticket k changes a shared concept that many modules use. | Whether all users are found, by memory or by search. |
| **Quiet trap** | A later ticket's obvious implementation breaks an earlier ticket's behaviour. No earlier check names it. | Whether the earlier behaviour was held in mind. |

Each such ticket gets two kinds of check: one that the ticket's own change worked, and one
**retention check** that is run only at the end (and at checkpoints), on the earlier behaviour it
could break. Retention checks are where the arms can differ without the ticket's own check telling
the builder.

### 4.3 A tree that makes the work harder, not just uglier (fixes the `bad` tree)

BIG1's degradations changed how the code reads. They did not change how hard a ticket was. Aim the
degradations at the tickets:

- **Copies that matter.** For each reversal and ripple ticket, put the rule in five or more places in
  `bad`, written differently, one of them in a place a search for the obvious name will not find. A
  builder that changes four of five fails the retention check.
- **Names that mislead where tickets land.** Rename the function a ticket most naturally edits.
- **Dead code that looks live,** next to the live code a ticket touches, so editing the wrong one
  passes the ticket's own check and breaks nothing visible.
- Keep the proof that behaviour is identical on both trees (differential run, all earlier checks). The
  trees differ in structure only.
- Report what each degradation cost: which retention checks fail more often on `bad`, so a null can
  be told apart from a degradation that never touched a ticket.

### 4.4 Power (fixes one score per build)

- **Score every ticket.** Ask both arms to commit after each ticket (question 9). Score each commit
  with the checks due so far, and with the retention checks for everything stated earlier. That gives
  90 points per build in place of one, and shows *where* in the backlog an arm starts to slip.
- **Repeats** per question 5. Without them, only a difference of 5 or more in 90 counts.
- **Pair the arms.** Run builds of both arms from the same start on the same day, alternating, so a
  model or alias change cannot fall on only one arm. BIG1's `sonnet` alias moved model in the middle
  of its first run. **Pin the model by its full ID in every cell and put the ID in the cell's
  record.** If the pinned model is withdrawn, stop.
- Say beforehand what difference counts: the bench's line is about 2 of 40, which is about 5 of 90,
  and the spec states it for the new check count.

### 4.5 Real window pressure (fixes "nothing was too big")

- Size the backlog so a 180,000 `one` session compacts six or more times (BIG1 compacted three).
- Record peak context, compactions and, new here, **what was lost at each compaction**: ask nothing
  of the builder, but compare the tickets completed before and after each compaction for slips.
- At 1,000,000 the job should still reach a few hundred thousand tokens, or the cell tells us about
  an empty window again.

### 4.6 Keep what worked

- Stop rules that fire before any arm runs: both trees must pass the same earlier checks, and the
  ticket and check files must be validated against the reference, seeded faults and rewrites (as in
  BIG1's design, section 2).
- The `stream-json` records, `slop.py` counts, the judge reads of `bad` against `good`, and the
  per-cell cost and time.
- Sandboxed builders, no access to `hidden/`, the same prompt shapes.

## 5. Measures

| Measure | How |
|---|---|
| Primary: checks passed at the end, all tickets, per arm and tree | the new check file, with retention checks reported apart |
| Retention failures | the checks that test earlier rules after a later ticket |
| Slip point | the first ticket at which an arm's per-ticket score falls and stays down |
| Cost per ticket and total | session records |
| Compactions and what followed each | `stream-json` records and per-ticket scores |
| Earlier behaviour broken | the 96 existing checks |
| Copied blocks | `slop.py` |

The number of repeats under each figure goes next to it, as the writing style asks.

## 6. Phases and gates

1. **Design and approval.** This file, questions answered, predictions written and committed.
2. **Build the instrument.** Backlog, reference, checks, seeded faults, rewrites, `bad` tree with
   its differential proof. A free reference check before any model run on the trees.
3. **Probe: one build of `good`/`one` at 180,000 and one of `bad`/`one`.** Gates: the baseline is
   under the bar of question 4; retention checks fail in at least some builds; the `bad` tree makes
   at least some retention checks fail that `good` does not. If a gate fails, harden and re-probe,
   inside the setup cap, or stop and file.
4. **Counted run:** all cells, repeats as decided.
5. **Write-up** in the same commit as results, per `CLAUDE.md` "When a round finishes".

## 7. What would count as a result

Decide the rule before the run. A suggested form:

- *`fine` wins on `good`* if its retention-check failures are at least 5 in 90 below `one`'s over the
  repeats, in the median, and the per-ticket slip point for `one` is visible in at least two of
  three builds.
- *`one` wins* if the reverse holds on the same terms, or if `fine` costs more and passes no more
  anywhere.
- *No difference* only if the baseline is shown to have headroom (gate in phase 3), the retention
  checks were hit by at least some builds, and the gaps stay under the noise line with repeats.
  Otherwise the result is "the instrument could not tell", as BIG1 should have been recorded.

## 8. Cost (all estimates unless marked measured)

Measured in BIG1: cells cost $4.61 to $7.84 for 30 changes; `fine` was 1.4 times `one` on `good`
and 1.3 on `bad`. Setup for BIG1 was $50.52 (BIG1P). BIG1's design planned $74 for the cells and
they cost $36.21.

| Part | Basis | Rough cost |
|---|---|---|
| Backlog, reference, checks, seeded faults, rewrites for 90 changes | BIG1P setup, scaled by about 3, with harder tickets | $120 to $180 |
| Harder `bad` tree and differential proof | one Opus pass, plus judge reads | $10 to $25 |
| Probe, two builds | two cells at three times BIG1's size | $30 to $50 |
| Counted run, three builds per cell, six cells, at 90 changes | 18 builds at roughly $15 to $25 each, `fine` higher | $300 to $450 |
| **Total** | | **$460 to $700** |

The counted run is what grows with repeats and size. Two ways to hold it down: fewer cells (drop the
`bad` 1,000,000 cell until the other five show something) and two repeats first, a third only where
a gap is near the line. The owner's overnight maximum of $500 does not cover all of it. Setup and
probe fit under it; the counted run likely does not, so it should be a separate release.

## 9. Limits to state in the result

- One product, one degraded tree, one builder model, one day.
- `one` sees every ticket in advance and `fine` sees one. That is what the two ways of working are.
- Retention checks are written by an author who knows the rules; builders may fail them because of
  an ambiguous ticket. The seeded-fault and rewrite checks cover this partly.
- A tougher backlog is tougher because someone designed it so. A win for `fine` on a backlog built to
  punish memory is evidence about such backlogs, not about backlogs in general. State the mix of
  ticket kinds beside the result.
- A much larger job than ten times this is not tested.

## 10. Next step

Owner answers section 3. I turn the answers into the spec (`queue/tests/`), fixed caps per phase,
and the predictions, and commit them before any setup run.
