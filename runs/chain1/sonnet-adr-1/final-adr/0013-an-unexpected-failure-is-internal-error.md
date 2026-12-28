# 0013 An unexpected failure is `internal_error`

A failure that is not the caller's doing, such as an unreachable database, still prints the error
shape and exits 1, with the code `internal_error`. The detail goes to standard error only.
