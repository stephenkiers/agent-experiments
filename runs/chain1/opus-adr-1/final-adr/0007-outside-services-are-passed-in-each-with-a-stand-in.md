# 0007 Outside services are passed in, each with a stand-in

Anything outside the process (a receipt reader, a clock, an id source) is reached through an
interface that is passed in where it is used. Each has a stand-in used by the tests. When an
outside service fails, the engine says so and keeps what it has; it never guesses. For a receipt
reader that is down, record 0021 says how.
