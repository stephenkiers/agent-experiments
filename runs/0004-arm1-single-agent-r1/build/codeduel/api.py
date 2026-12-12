"""Routes every request and turns rule errors into HTTP answers."""

import re
from typing import Mapping, NamedTuple

from . import duel_api, practice_api
from .duel import DuelConflict, NotInDuel
from .game import GameOver, InvalidGuess
from .players import InvalidName
from .store import NotFound


class Request(NamedTuple):
    headers: Mapping
    body: bytes


def health(state, request):
    return 200, {"status": "ok"}


ROUTES = tuple(
    (method, re.compile(pattern), handler)
    for method, pattern, handler in
    (("GET", r"/health", health), *practice_api.ROUTES, *duel_api.ROUTES)
)

# error type: (status, message; None means use the error's own)
ERRORS = {
    InvalidGuess: (400, None),
    InvalidName: (400, None),
    duel_api.Unauthorized: (401, None),
    NotInDuel: (403, "You are not playing in this duel."),
    NotFound: (404, None),
    GameOver: (409, None),
    DuelConflict: (409, None),
}


def dispatch(state, method, path, request):
    for route_method, pattern, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match and route_method == method:
            try:
                return handler(state, request, *match.groups())
            except tuple(ERRORS) as error:
                status, message = ERRORS[type(error)]
                # args[0], because str() of a KeyError adds quotes
                return status, {"error": message or error.args[0]}
    return 404, {"error": "There is nothing at this address."}
