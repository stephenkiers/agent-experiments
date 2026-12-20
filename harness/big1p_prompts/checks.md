You are writing black-box acceptance checks for change tickets to a small Python service.

The folder you are in holds:
- service/ : the service as it is before any of the tickets;
- CONTRACT-signup.md, CONTRACT-rooms-meals-costs.md : its HTTP contract;
- tickets/ : all 30 tickets, done in order. AUTHOR-NOTES.md says which rules later tickets depend on;
- kit/big1/lib.py, kit/big1/checks.py : the check registry, helpers and runner;
- kit/signup/tests/club.py : the Club helper (server, clock, mail, calls); changes.py beside it shows
  the style of earlier checks. kit/big1/old-export.json is an export made by service/.

Write the checks for tickets {first:02d} to {last:02d} only, in kit/big1/checks/t{first:02d}_{last:02d}.py
(`from lib import *`, then functions decorated with @check(ticket, "a") and so on).

Rules:
1. Three checks for each ticket (parts "a", "b", "c"), each testing a different thing the ticket asks
   for, so that one can fail while the others pass.
2. A check may depend ONLY on what a ticket or a contract file states. Not on anything you read in the
   service's code, and not on a field, value, wording, status code, mail kind or order that no ticket
   or contract states. Accept every reasonable way of building what the ticket says: compare sets
   where order is not stated, allow extra fields, find things in mail text without assuming the layout.
3. Where a ticket depends on a rule stated in an earlier ticket, at least one of its checks must test
   that the rule is honoured there.
4. Each check must FAIL on service/ as it is today (also the checks that say "this is left out": make
   them first require the new thing to work), and must pass on a correct build both right after its
   ticket and after all 30 tickets. Read the later tickets so that nothing they change breaks it.
5. Set the clock explicitly where dates matter. Do not rely on real time. The default clock is
   2027-01-10T12:00Z and the usual trip starts 2027-01-20T10:00Z; the club's zone is Europe/London.
6. Add tags=("wording",) to a check that looks at words in a message or mail, and tags=("export",) to
   one that looks at the export. These need a ticket or contract to state what they look for.

Run `python3 kit/big1/checks.py service --only {only}` if you can start servers here; every check
should fail for a reason that reads as "the new thing is not there", not "check broke". If servers
cannot start here, read your checks over with care instead. Do not edit lib.py, checks.py or club.py.
Reply with a few lines when done.
