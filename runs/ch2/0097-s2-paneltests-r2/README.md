# Stage 2: build, arm `paneltests`, repeat 2

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0013-s1-panel-strict-r2`. One change from the `panelcases` builds: the builder was told to write every worked example as an automated test first and build until all pass (`extra.json`, `rows.json` round 4).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
