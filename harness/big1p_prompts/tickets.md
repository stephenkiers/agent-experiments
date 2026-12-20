You are writing a backlog of 30 change tickets for a small Python service that a walking club uses.
The folder you are in holds:

- service/ : the service's code as it is today;
- CONTRACT-signup.md and CONTRACT-rooms-meals-costs.md : what its HTTP calls do;
- earlier-tickets/ : eight tickets written earlier for this service, as a model of the style.

Write the 30 tickets to tickets/NN-short-name.md (NN from 01 to 30), in the order they are to be done.
Other developers will later do them one at a time; a developer may be given only one ticket and the
code as the earlier tickets left it.

The mix:
- 8 tickets adapted from earlier-tickets/ (keep their substance);
- 10 new changes within rooms (cabins), meals or costs;
- 6 changes that cut across two or three areas;
- 6 changes that build on or revise a change made at least 10 tickets earlier.
Spread the four groups through the order.

Required:
1. Time zones. Members can have a time zone, and the club has members in Bishkek (Asia/Bishkek, UTC+6)
   and in Roatan (America/Tegucigalpa, UTC-6). Several tickets must depend on it in ways where the date
   or a deadline differs between those two members. Introduce it in an early ticket.
2. At least six club rules that are each stated exactly once, in one early ticket (say "from now on,
   everywhere ..." or similar), and are depended on by at least one ticket 15 or more places later.
   The later ticket must NOT restate the rule; it just asks for something where the rule applies.
   Good rules are observable from outside: what an export holds, what a mail contains or leaves out,
   who is told, how money is rounded, whose local date is used, what a member may not see.
3. Each ticket states everything an outside observer could rely on: the calls, the field names, the
   values, the status codes of refusals (refusals carry a plain `message`), and the `kind` of any new
   mail. Nothing observable may be left for the developer to invent if a ticket or a later ticket would
   depend on it. Where the service already has a convention, you may rely on it only if it is written in
   a contract file.
4. Each ticket has about three distinct things that can each be observed separately over HTTP, mail or
   the export.
5. Nothing may change how the service behaves today for someone who sends none of the new fields and
   sets none of the new settings. Every change is additive or opt-in in that sense. The export must stay
   loadable with IMPORT_FILE, and an export made before these changes must still load.
6. A later ticket may refine an earlier one, but what the earlier ticket promised for its own examples
   should still hold unless the later ticket says plainly what now differs.
7. Keep each ticket short and in plain words, like the earlier ones (10 to 25 lines). It is what a club
   organiser or product owner would write. No implementation advice, no mention of tests.

Also write AUTHOR-NOTES.md (not part of any ticket): a table of the long-range rules (rule, ticket that
states it, later tickets that depend on it and how), the tickets that involve time zones with an example
where Bishkek and Roatan differ, and which group each ticket belongs to.

Read the code first, so the tickets fit what is there. Reply with a few lines when done.
