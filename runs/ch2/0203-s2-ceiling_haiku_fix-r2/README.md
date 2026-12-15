# Stage 2: fix session, arm `ceiling_haiku_fix`, repeat 2

Starts from the Haiku build of run `0200-s2-ceiling_haiku-r2` as that builder committed it. One new Sonnet
session reads the record (`DECISIONS.md`) and the code and fixes what does not match. It
sees no check and no result. `build/` is the code after the fix, `fix-change.txt` what the session
changed, `scores.json` every hidden check, `judge.json` a blind read by an Opus judge.
