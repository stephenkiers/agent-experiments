You are repairing a set of black-box acceptance checks and the reference build they are run against.

The folder you are in holds:
- service/ : a reference build of all 90 tickets, made by fresh model sessions, one ticket each;
- CONTRACT-*.md, tickets/ : what was asked; AUTHOR-NOTES.md, NOTES-31-60.md, NOTES-61-90.md list long-range
  rules and retention checks (the "retention" checks are parts r and s);
- kit/big2/checks/ : the checks (files t01_05.py ... t86_90.py; 01 to 30 are fixed, do not edit them);
  kit/big2/lib.py, kit/big2/checks.py, kit/signup/tests/club.py : runner and helpers (do not edit);
- kit/big2/failures.json : the checks that fail on service/ today, each with the reason, and for checks
  written with `until=M` the result on kit/big2/trees/<M-1> (the service as it stood just after ticket M-1).
  kit/big2/trees/ holds the service after each ticket NN.

For EVERY failing check decide who is wrong, by reading the ticket, the contract and the notes (not the code):
 (a) THE CHECK is wrong: it asks for something no ticket, contract or note states, or depends on a layout
     or wording the tickets leave free, or tests something a later ticket changes without `until=`, or has a
     plain bug. Fix the check (edit its file under kit/big2/checks/).
 (b) THE REFERENCE is wrong: the ticket states it plainly and the build missed it (a forgotten rule, a
     boundary, a place an older rule should apply). Do not edit service/. Write a fix in
     kit/big2/reference-fixes-31-90.json, a list of {{"from": N, "file": "club/x.py", "why": "...",
     "old": "exact text, once in that file", "new": "..."}}; `from` is the ticket after which the fix applies
     (the ticket that was meant to do it; the fix is applied to every snapshot kit/big2/trees/NN with
     NN >= from, and to service/). The fix must be small and must be the obvious correct code.
 Where both are partly wrong, do both. When the reference is wrong at a place that is a retention
 failure (an older place a later ticket should have changed), that is a genuine builder miss: fix the
 reference, do not weaken the check.

Check your work with `python3 kit/big2/checks.py <tree> --only T31a,T40r` (a copy of service/ with the fixes
applied is made by `python3 kit/big2/apply_fixes.py service <dest>`; run checks on <dest>), then the
whole set: `python3 kit/big2/checks.py <dest>`. The goal is: every check due passes on the fixed
reference, and every check with `until=M` passes on the fixed trees/<M-1>. Write kit/big2/repair-notes.md:
for each failing check, which side was wrong and why in a line. Reply with a few lines when done.
