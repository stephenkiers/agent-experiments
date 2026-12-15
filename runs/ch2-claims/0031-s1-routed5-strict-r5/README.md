# Stage 1: routed5 asker arm, strict answerer, repeat 5

As `panel`, with five viewpoints picked for this request by one router call from a library of 15 (see `n5.py`). Questions only; nothing is built. The person answers at most 40 questions and then
15 follow-ups, in the arm's order. `transcript.md` is what a builder would be given;
`rows.json` has every question with its rank, answer, and the decisions the marker says it asked
about and revealed (a decision revealed but not asked about is a leak). `summary.json` has the counts.
