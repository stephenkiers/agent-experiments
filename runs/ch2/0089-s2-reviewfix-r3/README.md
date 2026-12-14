# Stage 2: build, arm `reviewfix`, repeat 3

What the builder knew: the request and the stage 1 transcript in `runs/ch2/0013-s1-panel-strict-r2`. One step added to the `panel` builds: a reviewer read the code under two briefs and the builder fixed every finding. The client's replies in `extra.json` are for measurement and never reached the builder (`extra.json`, `build/REVIEW.md`).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
