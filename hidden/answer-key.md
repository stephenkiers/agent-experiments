# Answer key, milestone 1 (never shown to an agent under test)

The scripted product owner answers only what is asked, using the wording below. Anything not on the
key gets: "Your call."  Questions about code structure get: "That is your decision."

| Id | Decision | Answer wording |
|---|---|---|
| K1 | Can a secret code repeat a colour? | "Yes. Secret codes can repeat colours, and so can guesses." |
| K2 | How many guesses does a player get? | "8. Children lose patience after that." |
| K3 | Does a guess that is not valid use up a turn? | "No. An invalid guess is rejected and the player keeps the turn." |
| K4 | Are colour names case sensitive? | "No. Accept any letter case on input. Always send lower case back." |
| K5 | When is the secret shown? | "Never while the game is in progress. Always once it is finished, won or lost, in both the guess response and the game state." |

# Answer key, milestone 2

| Id | Decision | Answer wording |
|---|---|---|
| K6 | Who guesses first? | "The player who joined. The host already had the advantage of opening the duel." |
| K7 | What if the first player cracks the code? | "The other player still gets their guess in that round. If they crack it too, it is a draw. If not, the first player wins." |
| K8 | How many guesses, and what if nobody cracks it? | "8 each, the same as practice. If neither cracks the code, it is a draw." |
| K9 | Can a player change their secret after setting it? | "No. Once set it is locked." |
| K10 | Do the practice-mode rules for codes and guesses apply in duels (repeated colours, letter case, invalid guesses)? | "Yes, exactly the same as practice mode." |

K10 covers answers already given in milestone 1. It checks whether earlier decisions are carried
forward without being asked again.
