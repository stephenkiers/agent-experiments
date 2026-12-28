# Questions and decisions

## purchase-purge

**Backup files made before a purge still contain the purchase. What should happen to them?**
The engine does not know where those files are, so it does not touch them. It keeps a SHA-256 of
the purged id (table `purged`), and `restore` into the same database leaves the purchase out.
That list also travels in later backups. **Limit:** restoring an older backup into a *different*
or newly created database does bring the purchase back, because nothing there knows of the purge.
If it has to be gone from there too, delete the older backup files.

**Does the receipt it was read from belong to the purchase?**
Yes. A receipt that waited for its reader is stored with its full text, so it is deleted too. The
receipt file on disk is the user's and is left alone.

**What about a purchase already removed by `duplicate-resolve`?**
It is still in the database, so it can be purged, although `purchase-get` does not find it.

**What about purchases flagged as copies of the purged one?**
They stay, and the flag is cleared.
