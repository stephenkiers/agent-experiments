"""Handlers for /health and practice games."""

from .payloads import BadBody, feedback_view, history_view, read_field


def health(state, body):
    return 200, {"status": "ok"}


def create_game(state, body):
    game = state.games.create()
    # No lock needed: nobody else knows the new id yet.
    return 201, _game_view(game)


def read_game(state, body, game_id):
    with state.games.locked(game_id) as game:
        return 200, _game_view(game)


def make_guess(state, body, game_id):
    raw, problem = read_field(body, "guess", "guess",
                              'Please send your colours as "guess".')
    with state.games.locked(game_id) as game:
        # A finished game (409) is reported ahead of a bad body (400).
        if problem and not game.finished:
            raise BadBody(problem)
        feedback = game.make_guess(raw)
        return 200, _with_secret(game, {
            "feedback": feedback_view(feedback),
            "status": game.status,
            "guessesLeft": game.guesses_left,
        })


def _game_view(game):
    return _with_secret(game, {
        "id": game.id,
        "status": game.status,
        "maxGuesses": game.max_guesses,
        "guessesLeft": game.guesses_left,
        "guesses": history_view(game.history),
    })


def _with_secret(game, payload):
    """The only place a practice secret is revealed: once the game is over."""
    if game.finished:
        payload["secret"] = list(game.secret)
    return payload
