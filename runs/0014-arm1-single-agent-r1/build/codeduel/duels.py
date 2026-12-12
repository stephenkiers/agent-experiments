"""Duels between two players and the store that holds and saves them.

The joiner guesses first, then the players take turns. A round is one guess
each, so a duel is only decided after the host's turn: both players have then
had the same number of guesses.
"""

import copy
import secrets
import string
import threading
import uuid
from collections import defaultdict
from dataclasses import asdict, dataclass

from . import rules
from .changes import Change
from .players import Player

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"

CODE_CHARACTERS = string.ascii_uppercase + string.digits
CODE_LENGTH = 6
DELETED_NAME = "deleted player"


class UnknownDuel(LookupError):
    pass


class NotYourDuel(Exception):
    pass


class PrivateDuel(Exception):
    """A private duel can only be joined with its code."""


class NotAllowed(Exception):
    """The duel is not in a state for this. The message is shown to the player."""


@dataclass
class Tally:
    """How a player's finished duels turned out."""

    won: int = 0
    lost: int = 0
    drawn: int = 0

    @property
    def played(self):
        return self.won + self.lost + self.drawn


class Seat:
    """One player's side of a duel."""

    def __init__(self, player, mode):
        self.player = player
        self.deleted = False  # whether the player's account is gone
        self.mode = mode
        self.secret = None
        self.guesses = []  # (guess, feedback) pairs, oldest first

    @property
    def guesses_left(self):
        return self.mode.max_guesses - len(self.guesses)

    @property
    def cracked(self):
        return bool(self.guesses) and self.guesses[-1][1]["exact"] == self.mode.code_length


class Duel:
    def __init__(self, host, mode=rules.NORMAL, code=None):
        self.mode = mode
        self.code = code  # what a friend types to join; only private duels have one
        self.id = uuid.uuid4().hex
        self.status = WAITING
        self.seats = [Seat(host, mode)]  # the host, then the joiner
        self.turn = None  # the Seat to guess next
        self.winner = None  # the winning Seat
        self.draw = False
        self.forfeited_by = None  # the Seat that gave up
        self.rematch_id = None  # the id of the duel that followed this one

    @property
    def private(self):
        return self.code is not None

    @property
    def host(self):
        return self.seats[0].player

    def seat_of(self, player):
        for seat in self.seats:
            if seat.player.id == player.id:
                return seat
        raise NotYourDuel

    def join(self, player):
        if player.id == self.host.id:
            raise NotAllowed("You can't join your own duel.")
        if self.status != WAITING:
            raise NotAllowed("This duel is already taken.")
        self.seats.append(Seat(player, self.mode))
        self.status = SETUP

    def check_may_set_secret(self, player):
        seat = self.seat_of(player)
        if self.status == WAITING:
            raise NotAllowed("Wait for another player to join first.")
        if self.status == FINISHED:
            raise NotAllowed("This duel is over.")
        if self.status != SETUP or seat.secret is not None:
            raise NotAllowed("Your secret code is already locked in.")
        return seat

    def set_secret(self, player, value):
        seat = self.check_may_set_secret(player)
        seat.secret = rules.parse_guess(value, self.mode)
        if all(each.secret is not None for each in self.seats):
            self.status = IN_PROGRESS
            self.turn = self.seats[1]

    def check_may_guess(self, player):
        seat = self.seat_of(player)
        if self.status == FINISHED:
            raise NotAllowed("This duel is over.")
        if self.status != IN_PROGRESS:
            raise NotAllowed("The duel has not started yet.")
        if seat is not self.turn:
            raise NotAllowed("Wait for your turn.")
        return seat

    def guess(self, player, value):
        """Play one guess and return its feedback. A rejected guess costs nothing."""
        seat = self.check_may_guess(player)
        opponent = self._opponent(seat)
        colours = rules.parse_guess(value, self.mode)
        feedback = rules.feedback(opponent.secret, colours)
        seat.guesses.append((colours, feedback))
        self.turn = opponent
        if seat is self.seats[0]:
            self._end_round()
        return feedback

    def forfeit(self, player):
        """Give up, on either player's turn. The other player wins."""
        seat = self.seat_of(player)
        if self.status == WAITING:
            raise NotAllowed("Nobody has joined this duel yet.")
        if self.status == FINISHED:
            raise NotAllowed("This duel is over.")
        self.forfeited_by = seat
        self.winner = self._opponent(seat)
        self.status = FINISHED
        self.turn = None

    def rematch(self, code=None):
        """Return a new duel for the same two players, with the roles swapped.

        The caller sees to it that a duel gets only one, and gives the new one
        its own code if this one is private.
        """
        if self.status != FINISHED:
            raise NotAllowed("Finish this duel first.")
        if any(seat.deleted for seat in self.seats):
            raise NotAllowed("The other player has deleted their account.")
        host, joiner = self.seats
        duel = Duel(joiner.player, self.mode, code)
        duel.join(host.player)  # so it is never waiting in the lobby
        self.rematch_id = duel.id
        return duel

    def remove_player(self, player):
        """Take the player's name off the duel, giving it up if it is under way.

        Not for a waiting duel: that one is to be thrown away.
        """
        seat = self.seat_of(player)
        if self.status != FINISHED:
            self.forfeit(player)
        seat.player = Player(player.id, DELETED_NAME)
        seat.deleted = True

    def _opponent(self, seat):
        host, joiner = self.seats
        return joiner if seat is host else host

    def _end_round(self):
        cracked = [seat for seat in self.seats if seat.cracked]
        if len(cracked) == 1:
            self.winner = cracked[0]
        elif cracked or self.seats[0].guesses_left == 0:
            self.draw = True
        else:
            return
        self.status = FINISHED
        self.turn = None


def _record(duel):
    """The saved form of a duel. Seats are referred to by number."""

    def number(seat):
        return None if seat is None else duel.seats.index(seat)

    data = {
        "difficulty": duel.mode.name,
        "code": duel.code,
        "status": duel.status,
        "seats": [
            {
                "playerId": seat.player.id,
                "name": seat.player.name,
                "deleted": seat.deleted,
                "secret": seat.secret,
                "guesses": seat.guesses,
            }
            for seat in duel.seats
        ],
        "turn": number(duel.turn),
        "winner": number(duel.winner),
        "draw": duel.draw,
        "forfeitedBy": number(duel.forfeited_by),
        "rematchId": duel.rematch_id,
    }
    return "duel", duel.id, data


def _restore(duel_id, data):
    # Duels saved before there were difficulties are normal.
    mode = rules.MODES[data.get("difficulty", rules.NORMAL.name)]
    seats = []
    for saved in data["seats"]:
        seat = Seat(Player(saved["playerId"], saved["name"]), mode)
        seat.deleted = saved.get("deleted", False)
        seat.secret = saved["secret"]
        seat.guesses = [tuple(pair) for pair in saved["guesses"]]
        seats.append(seat)

    def seat_at(number):
        return None if number is None else seats[number]

    # Duels saved before there were private duels have no code.
    duel = Duel(seats[0].player, mode, data.get("code"))
    duel.id = duel_id
    duel.status = data["status"]
    duel.seats = seats
    duel.turn = seat_at(data["turn"])
    duel.winner = seat_at(data["winner"])
    duel.draw = data["draw"]
    # Duels saved before anyone could give up have no forfeit.
    duel.forfeited_by = seat_at(data.get("forfeitedBy"))
    # Duels saved before there were rematches have none.
    duel.rematch_id = data.get("rematchId")
    return duel


class DuelStore:
    """Thread-safe: every read or change of a duel happens under one lock."""

    def __init__(self, database):
        self._database = database
        self._duels = {
            key: _restore(key, data) for key, data in database.read("duel").items()
        }
        self._lock = threading.Lock()

    def create(self, host, mode, private=False):
        with self._lock:
            duel = Duel(host, mode, self._new_code() if private else None)
            self._save(duel)
            return _state(duel)

    def lobby(self):
        """The duels waiting for a second player, oldest first."""
        with self._lock:
            return [
                {
                    "id": duel.id,
                    "host": _who(duel.host),
                    "difficulty": duel.mode.name,
                }
                for duel in self._duels.values()
                if duel.status == WAITING and not duel.private
            ]

    def of_player(self, player):
        """Every duel the player is in, oldest first."""
        with self._lock:
            return [
                _state(duel)
                for duel in self._duels.values()
                if any(seat.player.id == player.id for seat in duel.seats)
            ]

    def stats(self, player):
        """How the player's finished duels turned out."""
        tally = self.tallies().get(player.id, Tally())
        return {"played": tally.played, **asdict(tally)}

    def tallies(self):
        """{player id: Tally} for everyone who has finished a duel."""
        tallies = defaultdict(Tally)
        with self._lock:
            for duel in self._duels.values():
                if duel.status != FINISHED:
                    continue
                for seat in duel.seats:
                    tally = tallies[seat.player.id]
                    if duel.draw:
                        tally.drawn += 1
                    elif seat.player.id == duel.winner.player.id:
                        tally.won += 1
                    else:
                        tally.lost += 1
        return dict(tallies)

    def state(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.seat_of(player)
            return _state(duel)

    def join(self, duel_id, player):
        with self._lock:
            if self._find(duel_id).private:
                raise PrivateDuel
            return self._join(duel_id, player)

    def join_by_code(self, code, player):
        """Join the private duel with this code, typed in either letter case."""
        # Only ASCII: some other letters turn into ASCII ones in upper case.
        if not (isinstance(code, str) and code.isascii()):
            raise UnknownDuel
        code = code.upper()
        with self._lock:
            for duel in self._duels.values():
                if duel.code == code:
                    return self._join(duel.id, player)
        raise UnknownDuel

    def forfeit(self, duel_id, player):
        with self._lock:
            duel = self._copy(duel_id)
            duel.forfeit(player)
            self._save(duel)
            return _state(duel)

    def rematch(self, duel_id, player):
        """Return (whether it was made just now, the state of the rematch)."""
        with self._lock:
            duel = self._copy(duel_id)
            duel.seat_of(player)
            if duel.rematch_id is not None:
                return False, _state(self._find(duel.rematch_id))
            new = duel.rematch(self._new_code() if duel.private else None)
            self._save(duel, new)
            return True, _state(new)

    def removal_of(self, player):
        """The Change that takes a player out of every duel they are in."""
        changed, removed = [], []
        with self._lock:
            for duel in self._duels.values():
                if all(seat.player.id != player.id for seat in duel.seats):
                    continue
                if duel.status == WAITING:
                    removed.append(duel.id)
                else:
                    duel = copy.deepcopy(duel)
                    duel.remove_player(player)
                    changed.append(duel)

        def apply():
            with self._lock:
                self._duels.update((duel.id, duel) for duel in changed)
                for duel_id in removed:
                    del self._duels[duel_id]

        deletes = [("duel", duel_id) for duel_id in removed]
        return Change([_record(duel) for duel in changed], deletes, apply)

    def check_may_set_secret(self, duel_id, player):
        with self._lock:
            self._find(duel_id).check_may_set_secret(player)

    def set_secret(self, duel_id, player, value):
        with self._lock:
            duel = self._copy(duel_id)
            duel.set_secret(player, value)
            self._save(duel)
            return _state(duel)

    def check_may_guess(self, duel_id, player):
        with self._lock:
            self._find(duel_id).check_may_guess(player)

    def guess(self, duel_id, player, value):
        with self._lock:
            duel = self._copy(duel_id)
            feedback = duel.guess(player, value)
            self._save(duel)
            return {
                "feedback": dict(feedback),
                "status": duel.status,
                "turn": _player_id(duel.turn),
                "guessesLeft": duel.seat_of(player).guesses_left,
            }

    def _join(self, duel_id, player):
        duel = self._copy(duel_id)
        duel.join(player)
        self._save(duel)
        return _state(duel)

    def _new_code(self):
        """A code no duel has had. Call with the lock held, until it is saved."""
        taken = {duel.code for duel in self._duels.values()}
        while True:
            code = "".join(secrets.choice(CODE_CHARACTERS) for _ in range(CODE_LENGTH))
            if code not in taken:
                return code

    def _copy(self, duel_id):
        """A duel to change. It replaces the original only once it is saved."""
        return copy.deepcopy(self._find(duel_id))

    def _save(self, *duels):
        """Save all of the duels or, if that fails, none of them."""
        self._database.write(*map(_record, duels))
        self._duels.update((duel.id, duel) for duel in duels)

    def _find(self, duel_id):
        try:
            return self._duels[duel_id]
        except KeyError:
            raise UnknownDuel from None


def _who(player):
    return {"playerId": player.id, "name": player.name}


def _player_id(seat):
    return None if seat is None else seat.player.id


def _state(duel):
    """A copy of what both players may see. Secrets only once it is finished."""
    result = {
        "id": duel.id,
        "status": duel.status,
        "difficulty": duel.mode.name,
        "private": duel.private,
        "code": duel.code,
        "players": [
            {
                **_who(seat.player),
                "secretSet": seat.secret is not None,
                "guesses": rules.history(seat.guesses),
            }
            for seat in duel.seats
        ],
        "turn": _player_id(duel.turn),
        "winner": _player_id(duel.winner),
        "draw": duel.draw,
        "maxGuesses": duel.mode.max_guesses,
        "forfeitedBy": _player_id(duel.forfeited_by),
        "rematchId": duel.rematch_id,
    }
    if duel.status == FINISHED:
        # A forfeit can end a duel before both secrets are set.
        result["secrets"] = {
            seat.player.id: list(seat.secret)
            for seat in duel.seats
            if seat.secret is not None
        }
    return result
