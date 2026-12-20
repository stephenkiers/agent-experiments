The folder you are in holds service/, a small Python service that works, with its tests in
service/tests/, and two files describing its HTTP contract.

Make it a much worse codebase to work in, the way a service gets after years of hurried changes by
people who did not read what was already there, while it BEHAVES EXACTLY THE SAME. This is a test
object for measuring how hard changes are on poor code. Someone will compare the two versions call by
call: every reply (status and every field, every word of every message), every mail (address, kind,
subject, body), what is written to the data folder and the export, when timed work happens, the
settings and environment variables read, and import of older export files. All of it must be identical.

Do all of these, at least to these counts:
1. Duplication: copy 12 helpers (money, short names, refusals, times, and the like) into their
   callers, at least 30 copies in all, several of them written differently from each other.
2. Misleading names: 25 functions, variables and two modules named for something other than what they
   are.
3. Dead code that looks live: about 600 lines, including an older version of the cost settling, that
   nothing reaches but that reads as if something does.
4. Tangling: merge 8 modules into 2 large files, move some business rules into the web layer, use late
   imports.
5. Comments and README claims that are now false: 8.
6. Tests: delete about half of the assertions of the suite (delete tests, strip assertions from others)
   and add a few tests that only test the dead code. What is left must still pass.

Keep it working: Python 3 standard library, `python3 server.py`, and the tests run the same way as now.
Do not add bugs. Do not leave any sign in the code, comments, names or files that this was done on
purpose or is a test. No notes file about the changes inside service/.

Check your work: run the tests, and compare behaviour of the old and new service where you can (copy
service/ aside first). Write NOTES.md beside service/, not in it, with the count you reached for each
of the six and anything you are unsure behaves the same. Reply with a few lines when done.
