# Stage 2: build, arm `guesswhy`, repeat 3

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0013-s1-panel-strict-r2`. One change from the `panelguess` builds: each guess gives the situation, what the developer will do, why, and the assumption it rests on (`extra.json`, `rows.json`).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
