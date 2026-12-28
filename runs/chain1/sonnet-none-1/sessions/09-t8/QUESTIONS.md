# Open questions, and what was decided

1. **What is `reader` for receipts that were read before this change?** It was not recorded, so
   they cannot be told apart from typed-in purchases. They show `null`.
2. **A file that cannot be read as text (not UTF-8, a directory, no permission) while its reader is
   down.** It fails as it does when the reader is up (`invalid_input` or `not_found`) and nothing
   is kept waiting, since there is no text to keep.
3. **What counts as text "the reader cannot make sense of" on retry?** Anything that would have
   been `invalid_input` had the reader been up: a wrong layout or `TOTAL`, and also values no
   purchase may have (such as a date that is not on the calendar, or no items at all).
4. **Names in `READERS_DOWN` that are no reader, and spaces around names.** Unknown names are
   ignored, and the spaces do not count.
5. **The same file read twice while its reader is down.** Both wait. When retried, the second is
   marked as a possible duplicate, as it would be had both been read at once.
