# Stage 2: build, arm `follow`, repeat 1

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0005-s1-one-strict-r3`. One change from the `one` builds: one more round of questions that follow earlier answers forward (`extra.json`, `rows.json` round 3).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
