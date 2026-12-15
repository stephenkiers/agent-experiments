# Stage 2: fix session, arm `names_haiku_fix`, repeat 1

Starts from the Haiku build of run `0204-s2-names_haiku-r1` as that builder committed it. One new Sonnet
session reads the record (`ANSWERS.md`) and the code and fixes what does not match. It
sees no check and no result. `build/` is the code after the fix, `fix-change.txt` what the session
changed, `scores.json` every hidden check, `judge.json` a blind read by an Opus judge.
