"""Practice mode routes.

Each handler takes the state, the request and the path parameters,
and returns (status code, JSON-ready dict).
"""

from .game import Game, InvalidGuess
from .payloads import feedback_view, history_view, read_field


def with_secret(view, game):
    """The secret is shown only once the game is finished."""
    if game.finished:
        view["secret"] = game.secret
    return view


def game_view(game_id, game):
    return with_secret({
        "id": game_id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": history_view(game.guesses),
    }, game)


def create_game(state, request):
    game_id = state.games.add(Game())
    with state.games.open(game_id) as game:
        return 201, game_view(game_id, game)


def get_game(state, request, game_id):
    with state.games.open(game_id) as game:
        return 200, game_view(game_id, game)


def make_guess(state, request, game_id):
    with state.games.open(game_id) as game:
        # A finished game answers 409 whatever the body holds.
        value = None if game.finished else read_field(request.body, "guess", InvalidGuess(
            'Send your guess like this: {"guess": [4 colours]}.'))
        feedback = game.guess(value)
        return 200, with_secret({
            "feedback": feedback_view(feedback),
            "status": game.status,
            "guessesLeft": game.guesses_left,
        }, game)


ROUTES = (
    ("POST", r"/games", create_game),
    ("GET", r"/games/([^/]+)", get_game),
    ("POST", r"/games/([^/]+)/guesses", make_guess),
)
