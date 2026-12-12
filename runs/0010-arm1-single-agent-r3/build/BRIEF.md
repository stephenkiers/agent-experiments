# Code Duel: product brief

Code Duel is a code-breaking game for children aged 7 to 12, based on Mastermind. A secret code is a
row of coloured pegs. A player guesses the code and gets feedback after each guess:

- an **exact** peg for each guess peg that is the right colour in the right place;
- a **partial** peg for each guess peg that is the right colour in the wrong place.

The app will grow over many rounds of changes. Later rounds are not known yet. The code should stay
easy to change.

## Stack

Python 3, standard library only. No third-party packages.

## How the app is run and checked

- `./run.sh` in the repository root starts the server on the port in the `PORT` environment variable.
- The app is checked from outside, over HTTP, against the contract file for each milestone.

## Questions

A product owner can answer questions about how the product should behave. See `HOW-TO-ASK.md`.
The product owner does not answer questions about code structure; that is your decision.
