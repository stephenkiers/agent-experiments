# Outstanding questions and next steps

## Outstanding questions

1. **On medium tickets, was it the owner's answers or flow3's process that won?** This is the main
   open question. Every medium win for F came with answers C never had. In three of the four, the
   judges also named correctness or completeness defects in C that F's review caught.
2. **How much owner time does each arm really cost?** Only cards were counted. A pipeline that asks
   17 questions may still save time if each one is quick and prevents a rework, or it may not.
3. **Do winners hold up after merge?** No escapes have been measured yet. A build that wins at
   judging could still need more follow-up fixes.
4. **Where is the line between small and medium?** The draft rule (3 units or fewer and no open
   choice means small) was written after round 1 and has not been tested on new tickets.
5. **Does a single agent fall behind on large tickets?** No large ticket was judged. The size study
   suggests review catches more on larger diffs, but it cannot say whether more slips through.
6. **Would non-Opus judges agree?** Every judge was Opus, the same model as C.
7. **How much of F's result depends on outside help?** In round 2, F needed help from the
   orchestrating session on every child of A-2.

## Next steps

### Round 1b: same answers for both arms

The clean test of question 1.

- Pick 2 or 3 medium tickets with open decisions.
- Run F as usual until its plan is final and every plan card is answered.
- Fold F's final answered plan (its decisions file included) into a plan file for C. Start C **from
  the same base commit** F started from.
- Judge blind, with two judges, preferably including one that is not Opus. Randomise the letters by
  a recorded draw, and strip flow3's marks (spec-blind file names, records) from F's diff where
  possible.
- Read the result:
  - If C matches F, the value is in the grooming, and "groom, then one agent" is the cheap path for
    mediums.
  - If F still wins, the review rounds are earning their roughly $20 per ticket.
- Record C's cost both with and without the planning stage it borrowed from F.

### Time the owner

- Record owner minutes per card: shown, opened, answered.
- Record the orchestrator's minutes spent steering each arm, and the time and cost of writing C's
  plan.
- Keep reporting person wait separately, as here, but also report it alongside the active time, so
  the full cost of a parked pipeline is visible.

### Measure escapes after merge

- For every merged winner in this experiment, count the later fix PRs or issues that trace back to
  it, after 30 and 90 days.
- Do the same for the losing builds where a fair comparison exists. The losers were not merged, so
  this can only be done by checking the defects the later fixes address against the losers' diffs.

### Fix what the experiment found in flow3

Several of these are already filed or fixed in claude-helpers (for example #1117, #1118 and #1217).
The rest:

- A merge gate that says ready while the full check is red.
- Plan-split cards on tickets a single agent builds in one commit.
- Duplicate cards and re-asks of answered questions.
- No per-ticket base for child tickets.
- Test-edit cards that offer only "apply loosely" or "stall".

### The untested hypotheses

- **H5 (batch expert review).** Run one `/expert-review` over a range of merged cowboy PRs. Compare
  its confirmed findings and cost with the per-PR reviews of the same PRs.
- **H6 (epic on a feature branch).** Build an epic as cowboy sub-tickets on one feature branch with
  one expert review of the branch, against flow3 per ticket.

### Repeat builds

Build at least one small and one medium ticket twice per arm, to measure how much a second build of
the same arm differs before reading any single-pair gap as real.
