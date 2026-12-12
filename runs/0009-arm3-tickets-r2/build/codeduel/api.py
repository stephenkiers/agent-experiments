"""Entry point for requests: health and practice routes. No sockets here."""

from codeduel import duel_api, rules
from codeduel.apiutil import BadRequest, error, feedback, read_field, turns
from codeduel.game import GameFinished


def handle(app, method, path, body: bytes, authorization=None) -> tuple:
    """Answer one request as (status_code, dict)."""
    parts = path.split("?", 1)[0].split("/")[1:]

    if method == "GET" and parts == ["health"]:
        return 200, {"status": "ok"}
    if method == "POST" and parts == ["games"]:
        return 201, _game_state(app.games.create().snapshot())
    if method == "GET" and len(parts) == 2 and parts[0] == "games" and parts[1]:
        game = app.games.get(parts[1])
        if game is not None:
            return 200, _game_state(game.snapshot())
        return error(404, "game not found")
    if (method == "POST" and len(parts) == 3 and parts[0] == "games"
            and parts[1] and parts[2] == "guesses"):
        game = app.games.get(parts[1])
        if game is not None:
            return _guess(game, body)
        return error(404, "game not found")
    response = duel_api.handle(app, method, parts, body, authorization)
    if response is not None:
        return response
    return error(404, "not found")


def _guess(game, body):
    try:
        value = read_field(body, "guess")
    except BadRequest as invalid:
        return error(400, str(invalid))
    try:
        colours = rules.parse_guess(value)
    except rules.InvalidGuess as invalid:
        return error(400, str(invalid))
    try:
        snapshot = game.guess(colours)
    except GameFinished as finished:
        return error(409, str(finished))
    response = {
        "feedback": feedback(snapshot.turns[-1].feedback),
        "status": snapshot.status,
        "guessesLeft": snapshot.guesses_left,
    }
    return 200, _with_secret(response, snapshot)


def _game_state(snapshot):
    state = {
        "id": snapshot.id,
        "status": snapshot.status,
        "maxGuesses": snapshot.max_guesses,
        "guessesLeft": snapshot.guesses_left,
        "guesses": turns(snapshot.turns),
    }
    return _with_secret(state, snapshot)


def _with_secret(response, snapshot):
    # The snapshot has no secret while the game is in progress.
    if snapshot.secret is not None:
        response["secret"] = list(snapshot.secret)
    return response
