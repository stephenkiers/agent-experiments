# 0012 Input is bounded, and unexpected failures have one code

Amounts, quantities, line counts, text lengths and receipt files have fixed upper limits, listed in
README.md; input beyond them is `invalid_input`. A failure the engine did not expect is
`internal_error` with a fixed message, so that neither output nor standard error can hold input or
the connection string.
