# 0014 A split share keeps how it was worked out

Each share of a split line stores the method, the value given for it, and whether a leftover money
was placed on it. With the order of the shares, that is the reason for its amount (ADR 0006). It is
stored only; no command prints it. A share that was not split stores none of it.
