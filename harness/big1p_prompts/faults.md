You are proving that a set of black-box acceptance checks can fail: you seed one deliberate fault for
each check.

The folder you are in holds:
- service/ : a finished service that passes the checks (all 30 tickets are built);
- CONTRACT-*.md, tickets/ : what it was asked to do; AUTHOR-NOTES.md lists the rules later tickets depend on;
- kit/big1/checks/ : the checks; kit/big1/lib.py, kit/big1/checks.py, kit/big1/prove.py : their runner.

Your checks: tickets {first:02d} to {last:02d} (names T{first:02d}a ... T{last:02d}c).

For EACH of those checks write one file kit/big1/faults/<CHECK>.json:

  {{"note": "what is broken, in one line", "only": ["T01a"],
   "edits": [{{"file": "club/x.py", "old": "exact text", "new": "replacement"}}]}}

- `file` is relative to service/. Each `old` must occur exactly once in that file as it is now.
- The fault is a small, plausible mistake a builder could make on exactly the thing that check tests
  (a forgotten case, a wrong boundary, a rule from an earlier ticket not applied, a detail left out).
  Not a crash, not a syntax error, not removing the whole feature when a narrower mistake would do.
- Where a check tests a rule carried from an earlier ticket, the fault breaks that rule at that place only.
- The check named in `only` must FAIL with the fault in. Verify with
  `BIG1_KIT=$PWD/kit/big1 python3 kit/big1/prove.py service --only faults` if you can start servers
  here; if not, trace each fault through the check with care.
- If a fault cannot trip its check because the check is too weak or tests the wrong thing, say so in
  kit/big1/faults-notes-{first:02d}.md, naming the check and why.
- Do not edit service/, the checks or the runner. Reply with a few lines when done.
