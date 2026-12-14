# Stage 2: build, arm `review`, repeat 3

What the builder knew: the request only, no questions allowed. Built from the request alone; then five reviewers read the code, the client read their points, and the same builder fixed it (`extra.json`, `rows.json`, `build/REVIEW.md`).
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check, `outcomes.json` one of four outcomes per decision, `judge.json` a blind read of
the code by an Opus judge, `sessions/` the builder's sessions.
