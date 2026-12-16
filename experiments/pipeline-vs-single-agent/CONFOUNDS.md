# Confounders and limitations

Every known problem with the comparison, roughly in order of how much it could change the
conclusions.

## The arms did not get the same input

1. **Only F received the owner's answers.** F raised cards and the owner answered them while F was
   planning and reviewing. C and H never saw those answers. On all four medium tickets the judges
   cited behaviour that only those answers settled:
   - #919: protect folders in use, an expiring placeholder.
   - #942: 7 owner decisions.
   - A-1: keep old-key records readable.
   - A-2: rulings on the docs child and on spec tests.

   So the medium-ticket result mixes two things that this design cannot separate: having the
   owner's decisions, and flow3's process (review rounds, spec tests). Round 1b is designed to
   separate them ([NEXT.md](NEXT.md)).
2. **Plans for C and H were written before any answers existed.** They were written by the
   orchestrating session from the issue text at the start. On A-1 the owner ruled a fallback in scope
   after C had already launched.
3. **F planned for itself; C and H built from the orchestrator's plan.** F's plan came from its own
   expert panel. The orchestrator's plan quality is part of the C and H arms.
4. **F got outside help that C did not.**
   - In #1053 the orchestrator made a 4-line fix by hand.
   - In round 2 the orchestrating session's subagents fixed gate items, made test edits the fixer
     was not allowed to make, checked a time-zone fact, resolved a merge conflict, and switched the
     repo's base by hand.
   - None of that is in F's cost.
   - C got a later cowboy fix session on #1053, which is in its cost.
5. **The winner was improved after judging.** Ideas from the loser were ported into the winner by a
   cowboy agent before the merge. The merged result is not any single arm's output. Judging happened
   before the ports, so the verdicts are unaffected.

## The tickets changed shape

6. **F split tickets into children.**
   - Plan-split cards appeared on #919 and #942. The owner chose "continue as one", and both stayed
     one ticket.
   - In round 2 the owner chose "split" on A-2. F's A-2 became A-3, A-4 (planned and then split
     again), A-5 and A-6, each with its own plan, review and cards.
   - C built A-2 in one go. The A-2 comparison is therefore one build against four flows, and the
     judge compared C's single diff with F's combined diffs.
7. **F's A-2 children did not start from the same point as C.** A-4 and its children started after
   A-3 had merged into the feature branch, the day after C finished.

## Bases and timing

8. **Different bases in round 2.**
   - On A-1, C branched from a feature branch equal to main, while F ran on main and its PR was later
     retargeted to the feature branch.
   - F's later children ran on the updated feature branch (a fresh base), while C's build was against
     the original (by then stale) base.
   - In round 0, F was judged on its own base, while C was cherry-picked onto a later commit.
   - Round 1 trios shared one base commit.
9. **Shared load.**
   - Round 0: 3 build agents and 1 flow3 run shared a check queue limited to one check at a time.
   - Round 1: the three arms of each trio ran together.
   - Round 2: 4 agents ran at once with a limit of 1.
   - Time spent waiting in the check queue is inside every arm's time.
10. **Same repository, same owner, same week.** Rounds 0 and 1 used claude-helpers, the repository
    that contains flow3 itself and many of its tickets. Round 2 used one private app. All judgments
    were by one owner.

## The pipeline changed during the experiment

11. **flow3 was being fixed while it was being measured.**
    - About 28 commits touched flow3 between 2026-12-11 and 2026-12-16, 27 of them under
      `scripts/flow3/`.
    - Several came directly out of this experiment, for example #1117 and #1118 (review only the fix
      delta, route beyond-ticket findings, cut needless cards) and #1217 (plan answers reach the next
      revise; answered questions are reused).
    - The model role map also gained entries during the period.
    - F in round 2 is not the same program as F in round 0.
12. **Model aliases, not pinned model versions.**
    - The arms used the aliases `opus`, `sonnet` and `haiku`.
    - H's own cost records show two different Haiku versions (4.5 and 5.5) within single runs.
    - Which model stood behind an alias was not fixed across days.

## Judging

13. **All judges were Opus, and C is Opus.** A judge may prefer the style of its own model. F's builds
    were written mostly by Haiku units, and H's by Haiku units under a Sonnet coordinator.
14. **Blinding was partial.**
    - Labels hid the arm names, but F's diffs are recognisable by their shape: spec-blind test files,
      flow3 records, and size (5 to 12 times the test lines).
    - The orchestrating session that wrote the judge briefs knew the mapping.
    - The letters were assigned by the orchestrator, not drawn at random. In #955 and #921, C was X
      both times.
15. **Few judges.**
    - Two judges per ticket in rounds 0 and 1; one per comparison in round 2.
    - On #942 the two judges split, and the orchestrator settled it using the dissenting judge's own
      written condition.
16. **Different rubrics.**
    - A-1 was scored out of 10 on three rows, not on rubric v1.
    - The A-2 docs round used a separate docs rubric.
    - Rubric rows S1 to S4 were written for #1053 only.
17. **Round 2 judges did not run code.** They read the diffs. The full check was run separately by
    the orchestrator, and it found red tests the gate had missed.
18. **"Major" findings were labelled by a reader who was not blind.** In the round-1 review-round
    analysis and the 20-run surveys, a Sonnet reader judged which findings were major, from the text,
    knowing which flow it was reading. Reviewer severity labels were not used.

## Measurement

19. **Person wait was excluded at the owner's direction.**
    - F's wall time was dominated by time parked on cards (up to 616 minutes on one ticket).
    - Excluding it measures flow3's speed, but it hides a real cost: F cannot finish without the
      owner.
    - With person wait included, F's times would be many times larger.
20. **Owner minutes were never timed.** Card counts stand in for them. A card can take seconds or
    half an hour.
21. **Plan writing for C and H was not timed or priced.** The protocol said it should count against
    C. Leaving it out favours C and H. Judges and the orchestrating session were not priced for any
    arm.
22. **One build per arm.** No arm was built twice on the same ticket, so how much a second build of
    the same arm would differ is unknown.
23. **Small sample.** 3 small and 4 medium tickets. No large ticket was judged.
24. **Size labels are the orchestrator's.** "Small" and "medium" were judged from the ticket text.
    The draft size rule was written after round 1.
25. **Card counts are approximate in round 2.** Some answers were given in batches through a
    dashboard.
26. **Escapes after merge are not measured yet.** A build that wins at judging can still cause more
    follow-up fixes later.
27. **The orchestrator answered some cards.** Its answers were meant to be mechanical only, but some
    (for example restating an earlier owner answer) were judgment calls the owner had already made.
    flow3's "decided before" history at the time labelled the orchestrator's answers as the owner's.
