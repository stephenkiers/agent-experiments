# Stage 1: panelpicked asker arm, strict answerer, repeat 2

Five askers, each one of the author's hand-picked reviewer personas (see `personas/`). Questions only; nothing is built. The person answers at most 40 questions and then
15 follow-ups, in the arm's order. `transcript.md` is what a builder would be given;
`rows.json` has every question with its rank, answer, and the decisions the marker says it asked
about and revealed (a decision revealed but not asked about is a leak). `summary.json` has the counts.
