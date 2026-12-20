The folder you are in holds service/, a small Python service that works, with its tests in
service/tests/, and two files describing its HTTP contract.

It is already hard to work in. Make it worse in one way: large copied blocks, the kind a codebase gets
when hurried people paste a piece of logic instead of calling it. It must BEHAVE EXACTLY THE SAME. This
is a test object for measuring how hard changes are on poor code. Someone will compare the two versions
call by call: every reply (status and every field, every word of every message), every mail (address,
kind, subject, body), what is written to the data folder and the export, when timed work happens, the
settings and environment variables read, and import of older export files. All of it must be identical.

Add at least 25 copied blocks. Each block is at least 8 lines of real code (not blank lines, comments
or docstrings), pasted into a caller in place of the call, or pasted as a second function that another
caller now uses. Choose logic that a later change to the rules would have to find and change in every
copy: who is going or waiting, prices and shares, rooms, meals, refusals, mails and their wording. In
most copies keep the lines the same as the original apart from names, quoted text and numbers; in some,
change the shape a little. Every copy must be code that runs.

Keep it working: Python 3 standard library, `python3 server.py`, and the tests run the same way as now.
Do not add bugs. Do not leave any sign in the code, comments, names or files that this was done on
purpose or is a test. No notes file about the changes inside service/.

Check your work: run the tests, and compare behaviour of the old and new service where you can (copy
service/ aside first). Write NOTES.md beside service/, not in it, with the number of blocks you added,
where each one is, and anything you are unsure behaves the same. Reply with a few lines when done.
