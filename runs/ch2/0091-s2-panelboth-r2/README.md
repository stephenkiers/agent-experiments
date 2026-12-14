# Stage 2: build, arm `panelboth`, repeat 2

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0013-s1-panel-strict-r2`. Two changes from the `panelguess` builds, each tested alone before: one more round of at most 8 questions about the next two years, and the developer sent the client every name it was about to invent (`extra.json`, `rows.json`).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
