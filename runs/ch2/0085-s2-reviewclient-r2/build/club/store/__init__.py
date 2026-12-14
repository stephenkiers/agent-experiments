"""All SQL lives in this package, one module per kind of record.

Every function takes the connection from `Database.transaction()`, so it must be
called inside a transaction, and any of them may raise sqlite3.Error.
"""
