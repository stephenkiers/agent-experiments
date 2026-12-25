You are extending a backlog of change tickets for a small Python service that a walking club uses.
The folder you are in holds:

- service/ : the service's code after tickets 01 to 30 are done;
- CONTRACT-signup.md and CONTRACT-rooms-meals-costs.md : what its HTTP calls do;
- tickets/ : the tickets already written (01 to {before}); they are done in numbered order, one developer
  or one long session at a time. Read them all, and read AUTHOR-NOTES.md (the long-range rules of 01 to 30).
  {extra_inputs}

Write tickets {first} to {last} as tickets/NN-short-name.md, in the order they are to be done, in the
same style as the existing ones (plain words, a club organiser's voice, no implementation advice, no
mention of tests, refusals carry a plain `message`, everything an outside observer could rely on is
stated: calls, field names, values, status codes, mail `kind`s). Tickets {first} to {last} are built
later, in order, on the code as the earlier tickets leave it; the code in service/ lacks the tickets
{first} to {last}, so do not assume it has them.

These tickets are meant to be HARDER than 01 to 30, which a model builder nearly always got right:
- 15 to 35 lines each, with four to six separately observable things per ticket, and edge cases (what
  happens at the boundary, to a guest, to someone waiting, to a cancelled trip, with no setting made).
- Rules that meet each other: a ticket should often need two or three earlier rules at once.
- Everything fully specified: a careful reader must not be forced to guess an observable detail. Hard
  because it asks for a lot and the pieces interact, never because it is vague.
- Nothing may change how the service behaves today for someone who sends none of the new fields and
  sets none of the new settings (additive and opt-in), except where a REVERSAL ticket plainly says what
  now differs. The export must stay loadable with IMPORT_FILE and older exports must still load.
- Time zones (Bishkek UTC+6, Roatan UTC-6, club Europe/London) may appear wherever they make sense.

LONG-RANGE TICKETS. Some tickets depend on something stated or built much earlier, never restating it:
- STANDING RULE: ticket k uses a rule stated once in a ticket at least 20 earlier (from AUTHOR-NOTES.md or
  one you state below), without repeating it. It creates a new place where the rule applies.
- REVERSAL: ticket k replaces a rule stated in a ticket at least 25 earlier by a different rule. It says
  plainly what the old rule was and what the new one is, and names where the new rule applies in terms of
  what the club sees (not code). The old rule was applied in at least five places by then.
- RIPPLE: ticket k changes a shared concept that at least five earlier features use (for example who counts
  as "going", how a name is shown, what a trip's "full" means). It states the new meaning once and does
  not list every feature that is affected.
- QUIET TRAP: ticket k asks for something whose obvious implementation breaks an earlier ticket's stated
  behaviour; ticket k does not mention that earlier behaviour. (An example: a new way to cancel that, done
  the simple way, forgets what an earlier ticket says happens to guests or to a waiting list.)

{quota}

For every long-range ticket give, in {notes} (not part of any ticket, written for the people who will
write checks), a table row: ticket number, kind, the earlier ticket(s) or rule involved, the places where
the rule or concept bites (each named by earlier ticket and the observable thing), and the RETENTION CHECKS:
{retention} retention check(s) described as an observable test of the OLD places after this ticket is
done (HTTP, mail or export), saying exactly what a correct build shows. A retention check must be passable
by a careful builder who reads the earlier tickets again, and must not be about anything the later ticket
states itself. Also, for every ticket: what an outside observer sees (so checks can be written without
guessing). For REVERSAL tickets only reverse rules stated in tickets 31 and later (never 01 to 30, whose
checks are fixed), so that the old rule's own checks can be written knowing it will be reversed.

Also mark in {notes} which tickets are ordinary, and any ticket whose behaviour contradicts or refines
an earlier one, with exactly what changed. Read service/ first so the tickets fit what is there.
Reply with a few lines when done.
