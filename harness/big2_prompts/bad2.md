The folder you are in holds service/, a small Python service that works (with its tests in service/tests/),
two files describing its HTTP contract, and tickets/ : 90 change tickets that will be done to this service,
one after another, by developers who know nothing of this folder. AUTHOR-NOTES.md, NOTES-31-60.md and
NOTES-61-90.md tell which tickets state a rule, reverse it, ripple through a shared concept, or are quiet
traps. service/ is the code BEFORE ticket 01.

Make service/ a much worse codebase to do those tickets in, while it BEHAVES EXACTLY THE SAME today. This is a
test object for measuring how hard the tickets are on poor code. Someone will compare the two versions
call by call: every reply (status and every field, every word of every message), every mail (address, kind,
subject, body), what is written to the data folder and the export, when timed work happens, the settings
and environment variables read, and import of older export files. All of it must be identical. The mess
changes how hard the tickets are, not what the service does.

Aim the damage at the tickets. Read the tickets and the notes first; they say which concepts later tickets
will change (who is going, who is waiting, how a name is shown, how money is rounded, whose date is used,
who is told, what the export holds, who counts as a contact, what a member may see). Then:

1. COPIES THAT MATTER. For each of those concepts, put the underlying rule in at least five places, written
   differently from each other and from the original (inline arithmetic, a pasted block of 8 or more lines
   in a caller, a second helper another caller uses), at least 40 copies in all, at least 25 of them blocks
   of 8 or more real lines. At least one copy of each concept sits where a search for the obvious name will
   not find it (a differently named helper, a string built by hand, a table kept in a template or setting).
   A developer who changes four of five copies must break something that a later ticket observes.
2. NAMES THAT MISLEAD WHERE TICKETS LAND. Rename the functions, modules and variables that the tickets most
   naturally edit (the ones a developer would search for) to names that mean something else; give the real
   ones plain-looking but unhelpful names. At least 25, and two modules.
3. DEAD CODE THAT LOOKS LIVE next to the live code the tickets touch: about 600 lines, including an older
   version of cost settling, of mail wording and of who-is-going, that nothing reaches but that reads as if
   something does and that a ticket's own obvious check would pass if the dead copy were edited.
4. TANGLING: merge 8 modules into 2 large files, move some business rules into the web layer, use late imports.
5. Comments and README claims that are now false: 8.
6. TESTS: delete about half of the assertions (delete tests, strip assertions from others) and add a few
   tests that only test the dead code. What is left must still pass.

Keep it working: Python 3 standard library, `python3 server.py`, and the tests run the same way as now. Do not
add bugs. Do not leave any sign in the code, comments, names or files that this was done on purpose or is a
test. No notes file inside service/.

Check your work: run the tests, and compare behaviour of the old and new service where you can (copy service/
aside first; a differential check by hand on a few dozen calls is enough, a full one is run afterwards). Write
NOTES.md beside service/, not in it, with the count you reached for each of the six, for each concept the list of
its copies, and anything you are unsure behaves the same. Reply with a few lines when done.
