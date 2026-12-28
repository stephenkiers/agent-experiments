# Questions and decisions (T8)

- **What is `reader` for purchases stored before this change?** `null`, including those that came
  from `receipt-read`: nothing recorded which were read and which typed in, and guessing would be
  wrong.
- **The same file is read twice while its reader is down.** Both wait, and a retry adds both. The
  second is flagged as a duplicate, as it would be with the reader up.
- **A file that cannot be read as text (not UTF-8, a folder) while the reader is down.**
  `invalid_input`, and nothing waits: there is no text to keep.
- **A name in `READERS_DOWN` that is no reader, or spaces around a name.** Unknown names are
  ignored and spaces are trimmed.
