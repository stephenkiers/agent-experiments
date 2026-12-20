# N9: tests and change rounds, arm `testsafter_guarded`, repeat 2

One Sonnet build from the stored record of run `0079-s2-panelnames-r2` (its `ANSWERS.md`), then Q1's 8
changes, one fresh Sonnet session each. No questions. The arms differ only in the sentence about
tests (`manifest.json`). `stages.json` is the measurement after the build and after each change,
`diffs/` what each change committed, `sessions/` the sessions, `build/` the final tree,
`build-history.txt` its commits, `judge.json` a blind Opus read of the final tree, `faults.json`
(added afterwards by `harness/ch2/n9_faults.py`) the seeded faults the final test suite catches.
