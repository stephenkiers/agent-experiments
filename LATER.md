# Experiments to run later

These wait until the six arms have baselines and the run-to-run spread is known. Without that spread
there is no way to tell a real effect from noise.

Each one changes a single thing on top of one baseline arm (chosen once the baselines are in), keeps
everything else fixed, and is scored with the same hidden tests, change script and measures.

| Id | Change from the baseline | Question |
|---|---|---|
| L1 | The repository carries decision records (ADRs) that each milestone must add to and follow | Do written decisions reduce missed or forgotten decisions in later milestones? |
| L2 | The repository carries a lexicon: one agreed name for each thing in the product | Does fixed wording reduce drift in names and concepts across sessions? |
| L3 | L1 and L2 together | Is the effect more than the sum of the two? |
| L4 | One consistency reviewer ("North Star Nick": judges each change against the ADRs, lexicon and stated direction) | Does a reviewer whose only job is consistency matter, and does it need L1 and L2 to work? |
| L5 | One contrarian reviewer ("Contrarian Carl": argues against the plan) | Does one dissenting voice change the plan or the outcome? |
| L6 | The whole expert panel | The panel arms of the main protocol |
| L7 | The whole panel minus one expert, for each expert that L4 and L5 suggest matters | Which experts carry the panel's effect, if it has one? |

Notes
- L4 depends on L1 and L2: a consistency reviewer needs something to be consistent with. Run it both
  with and without them.
- Each row needs the same number of repeats as a baseline arm, so the list is ordered by what is
  cheapest and most likely to change a decision about the workflow. L1 to L3 need no extra model
  calls at all, only files in the repository.
- A row is dropped, not quietly skipped, if the baselines show the measures cannot detect a
  difference of the size it could plausibly make.
