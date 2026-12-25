You are writing black-box acceptance checks for change tickets to a small Python service.

The folder you are in holds:
- service/ : the service as it is after tickets 01 to 30 (none of the later ones are built);
- CONTRACT-signup.md, CONTRACT-rooms-meals-costs.md : its HTTP contract;
- tickets/ : all 90 tickets, done in numbered order. AUTHOR-NOTES.md (rules of 01 to 30), NOTES-31-60.md
  and NOTES-61-90.md (long-range tickets: kind, earlier tickets involved, places, retention checks, and
  what an outside observer sees) tell you what later tickets depend on;
- kit/big2/lib.py, kit/big2/checks.py : the check registry, helpers and runner;
- kit/signup/tests/club.py : the Club helper (server, clock, mail, calls); kit/big2/checks/ holds the
  finished checks for tickets 01 to 30 and any written so far, which show the style;
  kit/big2/old-export.json is an export made by service/.

Write the checks for tickets {first:02d} to {last:02d} only, in kit/big2/checks/t{first:02d}_{last:02d}.py
(`from lib import *`, then functions decorated with @check(ticket, "a") and so on).

Rules:
1. Three checks for each ticket (parts "a", "b", "c"), each testing a different thing the ticket asks
   for, so that one can fail while the others pass. Tickets are harder than 01 to 30: cover edge cases
   (a guest, a waiting member, a cancelled trip, no setting made, a boundary) across the three.
2. RETENTION checks. For every long-range ticket among yours, write the retention checks its row in the
   notes asks for, as parts "r" (and "s" if two): @check(ticket, "r"). A retention check tests an EARLIER
   behaviour (from the earlier ticket the notes name) after this ticket's change is in: it first sets up
   whatever the old behaviour needs, and must not mention or depend on anything this ticket introduces
   unless the notes say that is what the old place must now show. Retention checks are only run once the
   ticket is built. They must pass on a careful correct build.
3. A check may depend ONLY on what a ticket, a contract file or the notes state. Not on anything you read
   in the service's code, and not on a field, value, wording, status code, mail kind or order that no
   ticket or contract states. Accept every reasonable way of building what the ticket says: compare sets
   where order is not stated, allow extra fields, find things in mail text without assuming the layout.
4. Where a ticket depends on a rule stated earlier, at least one of its checks must test that the rule is
   honoured there.
5. Each check must FAIL on service/ as it is today (also checks that say "this is left out": first
   require the new thing to work; retention checks are the exception, see below), and must pass on a
   correct build both right after its own ticket and after all 90 tickets. Read the later tickets so that
   nothing they change breaks it. THE EXCEPTION: a rule that a later REVERSAL ticket replaces. A check of
   such a rule (the ticket's own checks, or a retention check whose behaviour is later reversed) must be
   written as @check(ticket, "a", until=M) where M is the reversing ticket: it is due only up to M - 1 and
   is not scored after. Retention checks of the reversing ticket itself test the NEW rule in the old places.
   Retention checks cannot fail on service/ for the "old behaviour is there" part, so they must also require
   something that only the new ticket's code provides (a first step of its feature), or else make clear
   in a comment at the top of the check that it passes on service/ (such a check is allowed).
6. Set the clock explicitly where dates matter. Do not rely on real time. The default clock is
   2027-01-10T12:00Z and the usual trip starts 2027-01-20T10:00Z; the club's zone is Europe/London.
7. Add tags=("wording",) to a check that looks at words in a message or mail, and tags=("export",) to one
   that looks at the export. These need a ticket or contract to state what they look for.

You can start servers here: run `python3 kit/big2/checks.py service --only {only}` and read the result;
a check of a new ticket must fail with a reason that reads as "the new thing is not there", not "check
broke". Do not edit lib.py, checks.py or club.py. Keep your own helper functions inside your file with
names that start with your range (e.g. `h{first}_`), as other files are written alongside yours.
Reply with a few lines when done.
