You are proving that a set of black-box acceptance checks can fail: you seed one deliberate fault for
each check.

The folder you are in holds:
- service/ : a finished service that passes the checks (all 90 tickets are built);
- CONTRACT-*.md, tickets/ : what it was asked to do; AUTHOR-NOTES.md, NOTES-31-60.md, NOTES-61-90.md list
  the long-range rules and the retention checks;
- kit/big2/checks/ : the checks; kit/big2/lib.py, kit/big2/checks.py, kit/big2/prove.py : their runner.

Your checks: tickets {first:02d} to {last:02d} (every check named T{first:02d}a ... in those tickets,
including retention checks named ...r and ...s; `grep -n "@check" kit/big2/checks/*.py` lists them).

For EACH of those checks write one file kit/big2/faults/<CHECK>.json:

  {{"note": "what is broken, in one line", "only": ["T01a"],
   "edits": [{{"file": "club/x.py", "old": "exact text", "new": "replacement"}}]}}

- `file` is relative to service/. Each `old` must occur exactly once in that file as it is now.
- The fault is a small, plausible mistake a builder could make on exactly the thing that check tests
  (a forgotten case, a wrong boundary, a rule from an earlier ticket not applied, a detail left out).
  Not a crash, not a syntax error, not removing the whole feature when a narrower mistake would do.
- A RETENTION check (part r or s) tests an older behaviour after a later ticket: the fault is the mistake
  a builder makes by changing the later ticket's code the obvious way and missing the older place: break
  the old behaviour at that one place only, leaving the later ticket's own feature working.
- A check written with `until=M` is not due on the finished service (it tests a rule ticket M reverses).
  For such a check write the fault against the service as it stood just after ticket M-1 instead: add
  `"at": M-1` to the file, and see kit/big2/trees/ (one folder per ticket NN, the service as it stood
  after that ticket) to take `old` text from. Check whether kit/big2/trees/ exists; if it does not, write
  the fault against service/ anyway and say in kit/big2/faults-notes-{first:02d}.md which checks need this.
- The check named in `only` must FAIL with the fault in. Verify with
  `BIG1_KIT=$PWD/kit/big2 python3 kit/big2/prove.py service --only faults --trees kit/big2/trees` if you
  can start servers here.
- If a fault cannot trip its check because the check is too weak or tests the wrong thing, say so in
  kit/big2/faults-notes-{first:02d}.md, naming the check and why.
- Do not edit service/, the checks or the runner. Reply with a few lines when done.
