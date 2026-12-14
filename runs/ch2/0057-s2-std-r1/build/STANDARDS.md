# Engineering standards for any small backend service

These apply to every service built for this owner, whatever the product.

1. **One check command.** A single command runs lint, type check and all tests. It passes before anything ships.
2. **Strict types.** No `any` or untyped values. Records with known fields are typed models, not loose maps. A fixed set of values is an enum, not a string.
3. **Validate at the boundary.** Every external input, environment variables included, is checked for type, format and length before use. Every configuration field is validated at startup.
4. **No swallowed failures.** No empty or catch-all handlers. Never return null or an empty value in place of an error, and never log an error and carry on. When unsure, refuse rather than allow.
5. **Documented contracts.** Each public function states its preconditions and every way it can fail, including database, network and file failures.
6. **Secrets stay out.** No secrets in code, logs or error messages.
7. **No hand-built structured text.** JSON, queries and shell commands are built by a serializer or parameterised call, never by joining strings with input.
8. **Atomic and retry-safe.** No check-then-act or read-modify-write without a transaction or lock. A retried operation is safe to repeat.
9. **Everything bounded.** Queues, retries, waits and growing collections each have an explicit limit.
10. **Resources released.** Connections, files and locks are released on every path, including errors.
11. **Domain language.** Names are the business's own terms, one per concept. Business rules live apart from storage and transport code.
12. **No unused code.** Every new function has a caller outside its tests. Every parameter is used. Nothing is built for future requirements.
13. **Verified dependencies.** Prefer the standard library or an established package to writing your own. Confirm each third-party call exists in the declared version. The build passes from a clean install.
14. **Tests that can fail.** Each test fails when the behaviour in its name is broken. No skipped tests. Tests never touch the real home directory.
15. **Diagnosable.** An error carries enough context to trace it to its request.
