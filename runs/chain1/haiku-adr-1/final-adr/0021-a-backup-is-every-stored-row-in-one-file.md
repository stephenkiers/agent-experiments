# 0021 A backup is every stored row in one file; restore only fills an empty database

`backup` writes everything the store holds to one JSON file, including what is undone. Each table
is kept as its rows, in the order they were added, with their ids and sequence numbers. The file
is marked with a format name and a version (`engine-backup`, 2), and the core checks only that
outer shape: anything else is `invalid_input`. Version 1 files (amounts in cents, ADR 0023) are
still read: their amounts are converted to the units of their currency when they are restored.

`restore` loads such a file into a database in which nothing is stored yet (`migrate` may have
run). Every table is loaded in one transaction, parents before children, and the sequences are
moved past the loaded rows. A database that already holds anything is `conflict`, and nothing
changes. Rows that do not fit the tables make it `invalid_input`, and the database stays empty.

The file holds the rows, not a copy of the outputs, so after a restore every command prints what
it printed on the database the backup was made from. A write over an existing file replaces it;
the file is not written atomically.
