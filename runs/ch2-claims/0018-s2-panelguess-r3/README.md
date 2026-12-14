# Stage 2: build, arm `panelguess`, repeat 3

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0006-s1-panel-strict-r3`. One change from the `paneldraft` builds: the plan lists only the developer's own choices, nothing the client already said (`extra.json`, `rows.json`).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
