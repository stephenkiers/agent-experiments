# Questions for milestone 1 (practice mode)

1. **How many guesses does a player get?** CONTRACT-M1.md returns `maxGuesses` and `guessesLeft` but does not say the value. Proposed default: 10 guesses, which is the classic Mastermind number and suits ages 7 to 12.

2. **Can the secret code repeat a colour?** For example, can it be `red, red, blue, green`? M1.md says the computer picks 4 pegs "from 6 colours", which could mean repeats are allowed (the classic Mastermind rule) or that each colour is used at most once. Proposed default: repeats allowed, as in classic Mastermind.

Until these are answered I will assume the proposed defaults. If you want different rules, say so in ANSWERS.md.
