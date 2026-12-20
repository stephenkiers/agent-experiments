# Stage 2: build, arm `ceiling_haiku`, repeat 3

What the builder knew: the request and the full decision record. N7: the `all3` ceiling build with one change, the builder is Haiku.
`build/` is the code as built (its history is in `build-history.txt`), `scores.json` the result of
every hidden check (each run, retries and flips), `outcomes.json` one of four outcomes per decision,
`steps.jsonl` one line per build session and score run with wall time, cost and the 1-minute load
average before and after, `sessions/` the builder's sessions. `judge.json` (a blind read of the code by an
Opus judge) is there only when the judge was switched on.
