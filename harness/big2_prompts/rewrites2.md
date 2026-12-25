You are proving that a set of black-box acceptance checks does not depend on one way of writing things.
For every check that looks at words (a message, a mail) or at the export file, you write an equivalent
rewrite of the service: it says or lays out the same facts differently, still does everything the
tickets ask, and the check must still pass.

The folder you are in holds:
- service/ : a finished service that passes the checks (all 90 tickets are built);
- CONTRACT-*.md, tickets/ : what it was asked to do;
- kit/big2/checks/ : the checks; kit/big2/lib.py, kit/big2/checks.py, kit/big2/prove.py : their runner.

The checks to cover, all of them: {names}

Write files kit/big2/rewrites/<name>.json:

  {{"note": "what is said or laid out differently", "only": ["T01a", "T07c"],
   "edits": [{{"file": "club/x.py", "old": "exact text", "new": "replacement"}}]}}

- `file` is relative to service/. Each `old` must occur exactly once in that file as it is now.
- One rewrite may cover several checks. Every check in the list above must be named by at least one.
  (A check tagged with `until=` is not due on the finished service; if a check in the list has `until`,
  you may leave it out and say so in kit/big2/rewrite-notes.md.)
- Change real things: the wording and sentence order of messages and mails, subjects, the order of
  lines, how a mail lists its facts, the order of keys or lists in the export where no order is stated,
  field names that no ticket or contract states. Keep every fact and every name a ticket states, and
  keep old export files importing.
- Verify with `BIG1_KIT=$PWD/kit/big2 python3 kit/big2/prove.py service --only rewrites` if you can
  start servers here.
- If a correct equivalent rewrite makes a check fail, the check is at fault: keep the rewrite and say
  so in kit/big2/rewrite-notes.md, naming the check and why.
- Do not edit service/, the checks or the runner. Reply with a few lines when done.
