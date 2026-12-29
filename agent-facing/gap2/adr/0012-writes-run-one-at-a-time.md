# 0012 Writes run one at a time

Each command is one transaction. Every writing transaction, migrations included, first takes the
same advisory lock, so two processes never change the same thing at once and "order added" is the
order in which the writes happened. Reads see one snapshot and take no lock.
