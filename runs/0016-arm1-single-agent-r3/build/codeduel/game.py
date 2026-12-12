"""Game rules. Knows nothing about HTTP or storage."""

import secrets
from collections import Counter
from dataclasses import dataclass

IN_PROGRESS = "in_progress"
WON = "won"
LOST = "lost"
MAX_HINTS = 2


class InvalidCode(ValueError):
    pass


class InvalidDifficulty(ValueError):
    pass


class GameFinished(Exception):
    pass


class HintRefused(Exception):
    pass


@dataclass(frozen=True)
class Rules:
    """What differs between difficulties."""

    difficulty: str
    colours: tuple
    code_length: int
    max_guesses: int


_SIX_COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
NORMAL = Rules("normal", _SIX_COLOURS, code_length=4, max_guesses=8)
HARD = Rules("hard", _SIX_COLOURS + ("pink", "white"), code_length=5, max_guesses=10)
DIFFICULTIES = {rules.difficulty: rules for rules in (NORMAL, HARD)}


def parse_difficulty(value):
    """Return the Rules a difficulty names, or raise InvalidDifficulty."""
    rules = DIFFICULTIES.get(value) if isinstance(value, str) else None
    if rules is None:
        raise InvalidDifficulty('Pick "normal" or "hard".')
    return rules


def random_code(rules):
    return [secrets.choice(rules.colours) for _ in range(rules.code_length)]


def parse_code(value, rules):
    """Return a guess or secret as a list of lower-case colours, or raise InvalidCode."""
    if not isinstance(value, list) or len(value) != rules.code_length:
        raise InvalidCode(f"Pick exactly {rules.code_length} colours.")
    # isascii() stops look-alike letters that lower() would turn into a-z.
    code = [c.lower() if isinstance(c, str) and c.isascii() else None for c in value]
    if any(colour not in rules.colours for colour in code):
        raise InvalidCode("Use only these colours: " + ", ".join(rules.colours) + ".")
    return code


def score(secret, guess):
    exact = sum(s == g for s, g in zip(secret, guess))
    # Colours in common, counting repeats, includes the exact matches.
    common = sum((Counter(secret) & Counter(guess)).values())
    return {"exact": exact, "partial": common - exact}


class Game:
    def __init__(self, secret, rules=NORMAL, owner=None):
        self.owner = owner  # player id, or None for an anonymous game
        self.secret = list(secret)
        self.rules = rules
        self.max_guesses = rules.max_guesses
        self.guesses = []  # [{"guess": [...], "feedback": {...}}]
        self.hints = []  # [{"position": int, "colour": str}]
        self.status = IN_PROGRESS

    def to_data(self):
        """Everything about the game, as plain values that can be saved."""
        return {
            "owner": self.owner,
            "difficulty": self.rules.difficulty,
            "secret": self.secret,
            "maxGuesses": self.max_guesses,
            "guesses": self.guesses,
            "hints": self.hints,
            "status": self.status,
        }

    @classmethod
    def from_data(cls, data):
        # Data saved before there were difficulties is all normal.
        rules = DIFFICULTIES[data.get("difficulty", NORMAL.difficulty)]
        # Data saved before games had owners is all anonymous.
        game = cls(data["secret"], rules, data.get("owner"))
        game.max_guesses = data["maxGuesses"]
        game.guesses = list(data["guesses"])
        # Data saved before there were hints has none.
        game.hints = list(data.get("hints", []))
        game.status = data["status"]
        return game

    @property
    def finished(self):
        return self.status != IN_PROGRESS

    @property
    def guesses_left(self):
        # Each hint costs a guess.
        return self.max_guesses - len(self.guesses) - len(self.hints)

    def guess(self, value):
        """Play one turn and return its feedback. A rejected guess costs nothing."""
        if self.finished:
            raise GameFinished("This game is over. Start a new one!")
        guess = parse_code(value, self.rules)
        feedback = score(self.secret, guess)
        self.guesses.append({"guess": guess, "feedback": feedback})
        if feedback["exact"] == len(self.secret):
            self.status = WON
        elif self.guesses_left == 0:
            self.status = LOST
        return feedback

    def hint(self):
        """Reveal one position of the secret, at the price of a guess.

        Positions the player has not yet got right are revealed first.
        A refused hint costs nothing.
        """
        if self.finished:
            raise GameFinished("This game is over. Start a new one!")
        if len(self.hints) >= MAX_HINTS:
            raise HintRefused(f"You've already had {MAX_HINTS} hints.")
        if self.guesses_left <= 1:
            raise HintRefused("Save your last turn for a guess!")
        hinted = {hint["position"] for hint in self.hints}
        position = min(
            (p for p in range(len(self.secret)) if p not in hinted),
            key=lambda p: (any(t["guess"][p] == self.secret[p] for t in self.guesses), p),
        )
        hint = {"position": position, "colour": self.secret[position]}
        self.hints.append(hint)
        return hint
