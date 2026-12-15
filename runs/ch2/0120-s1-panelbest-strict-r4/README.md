# Stage 1: panelbest asker arm, strict answerer, repeat 4

Five askers, each a reviewer persona chosen as the closest fit to the five viewpoints. Questions only; nothing is built. The person answers at most 40 questions and then
15 follow-ups, in the arm's order. `transcript.md` is what a builder would be given;
`rows.json` has every question with its rank, answer, and the decisions the marker says it asked
about and revealed (a decision revealed but not asked about is a leak). `summary.json` has the counts.
