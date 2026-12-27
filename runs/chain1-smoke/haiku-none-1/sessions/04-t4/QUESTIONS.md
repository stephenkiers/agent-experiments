# Questions for the ticket owner

## T4: what counts as an empty `text`

The ticket says a `text` that is empty is `invalid_input`. I took "empty" to mean the zero-length
string only. A text of spaces (such as `"  "`) is searched as written, so it finds purchases whose
merchant or line description contains two spaces. The other text fields in the engine (names,
descriptions) reject whitespace-only values, so if "empty" should mean that too, the check in
`purchaseFilter` (src/engine.ts) changes to `input.text.trim() === ""`.

Decision taken: zero-length is invalid; whitespace-only text is searched as written.
