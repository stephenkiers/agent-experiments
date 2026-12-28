# 0017 A backup is the stored rows

A backup holds every row of every table but the record of migrations, read at one moment, with a
checksum. The tables are found in the database's catalog, so a new table is included without a change
here. Restore fills only an empty database with the same migrations, in one transaction, and checks
the data before committing. A backup made before a later migration is restored with the version of
the engine that made it, and then upgraded by `migrate`.
