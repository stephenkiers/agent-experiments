# 0018 A receipt waits while its reader is down

A reader is an outside service that says whether it is up and turns text into a draft. When the one
asked for is down, the engine keeps the text and the path, then fails with `reader_unavailable`. No
other reader is tried, and nothing is parsed. A retry reads the waiting receipts in the order added,
from the kept text and outside any transaction, then adds them all in one unit of work, holding their
rows so that two retries cannot add one twice. A purchase is checked and written the same way as a
typed one, so rules and duplicate checks apply as things stand at the retry. A receipt that cannot be
made sense of is marked failed with why; one added is marked with its purchase. Both are kept, text
and all. Any other failure during a retry changes nothing. The text is stored as bytes, because it
may hold NUL.
