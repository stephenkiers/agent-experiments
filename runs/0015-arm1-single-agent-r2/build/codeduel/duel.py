"""Two-player duels and the saved collection of them."""

import copy
import secrets
import string
import threading
import uuid
from collections import Counter, defaultdict

from . import rules
from .players import PlayerDeleted

WAITING = "waiting"
SETUP = "setup"
IN_PROGRESS = "in_progress"
FINISHED = "finished"

HOST = 0
JOINER = 1
FIRST_TURN = JOINER  # the host already had the advantage of opening the duel

LEADERBOARD_SIZE = 10

# A private duel is joined by typing its code.
CODE_ALPHABET = string.ascii_uppercase + string.digits
CODE_LENGTH = 6


class DuelNotFound(Exception):
    pass


class NotYourDuel(Exception):
    pass


class PrivateDuel(Exception):
    """A private duel can only be joined with its code."""


class DuelConflict(Exception):
    """The action does not fit the duel right now. The message is for the player."""


class Seat:
    """One player's side of a duel."""

    def __init__(self, player, difficulty):
        self.player = player
        self.difficulty = difficulty
        self.secret = None
        self.history = []  # (guess, exact, partial)

    @property
    def guesses_left(self):
        return self.difficulty.max_guesses - len(self.history)

    @property
    def cracked(self):
        """Whether this player has guessed the other player's secret."""
        return any(exact == self.difficulty.code_length for _, exact, _ in self.history)


class Duel:
    def __init__(self, duel_id, host, difficulty, code=None):
        self.id = duel_id
        self.code = code  # only private duels have one
        self.difficulty = difficulty
        self.status = WAITING
        self.seats = [Seat(host, difficulty)]  # indexed by HOST and JOINER
        self.turn = None  # a seat index while in progress
        self.winner = None  # a Player; stays None for a draw
        self.forfeited_by = None  # the Player who gave up, if one did
        self.rematch_id = None  # the id of the rematch, once one is made

    @property
    def private(self):
        return self.code is not None

    def seat_of(self, player):
        for index, seat in enumerate(self.seats):
            if seat.player == player:
                return index
        raise NotYourDuel

    def join(self, player):
        if self.seats[HOST].player == player:
            raise DuelConflict("You can't join your own duel.")
        if self.status != WAITING:
            raise DuelConflict("Someone else has already joined this duel.")
        self.seats.append(Seat(player, self.difficulty))
        self.status = SETUP

    def set_secret(self, player, value):
        seat = self.seats[self.seat_of(player)]
        if seat.secret is not None:
            raise DuelConflict("Your secret code is already locked in.")
        if self.status != SETUP:
            raise DuelConflict("You can't pick a secret code right now.")
        seat.secret = rules.parse_code(value, "secret code", self.difficulty)
        if all(s.secret is not None for s in self.seats):
            self.status = IN_PROGRESS
            self.turn = FIRST_TURN

    def guess(self, player, value):
        """Play one turn and return (exact, partial).

        A rejected guess does not use up a turn.
        """
        index = self.seat_of(player)
        if self.status != IN_PROGRESS:
            raise DuelConflict("This duel isn't being played right now.")
        if index != self.turn:
            raise DuelConflict("It's not your turn yet.")
        seat, other = self.seats[index], self.seats[1 - index]
        guess = rules.parse_guess(value, self.difficulty)
        exact, partial = rules.score(other.secret, guess)
        seat.history.append((guess, exact, partial))
        self.turn = 1 - index
        if self.turn == FIRST_TURN:
            self._end_round()
        return exact, partial

    def forfeit(self, player):
        """Give up: the other player wins, whoever's turn it is."""
        index = self.seat_of(player)
        if self.status not in (SETUP, IN_PROGRESS):
            raise DuelConflict("You can't give up this duel right now.")
        self.forfeited_by = self.seats[index].player
        self._finish(winner=self.seats[1 - index].player)

    def rematch(self, code):
        """A new duel between the same two players, who swap roles.

        `code` is the new duel's own code if it is to be private, else None.

        It starts in setup, so it is never in the lobby. This duel remembers it.
        """
        if self.status != FINISHED:
            raise DuelConflict("Finish this duel before asking for a rematch.")
        if any(seat.player.deleted for seat in self.seats):
            raise DuelConflict("The other player has left Code Duel.")
        host, joiner = self.seats[JOINER].player, self.seats[HOST].player
        rematch = Duel(uuid.uuid4().hex, host, self.difficulty, code)
        rematch.join(joiner)
        self.rematch_id = rematch.id
        return rematch

    def _finish(self, winner):
        self.status = FINISHED
        self.turn = None
        self.winner = winner

    def _end_round(self):
        """Both players have had the same number of turns: see who has won."""
        cracked = [seat.player for seat in self.seats if seat.cracked]
        out_of_guesses = all(seat.guesses_left == 0 for seat in self.seats)
        if cracked or out_of_guesses:
            self._finish(winner=cracked[0] if len(cracked) == 1 else None)

    def to_record(self):
        return {
            "difficulty": self.difficulty.name,
            "code": self.code,
            "status": self.status,
            "turn": self.turn,
            "winner": self.winner.id if self.winner else None,
            "forfeitedBy": self.forfeited_by.id if self.forfeited_by else None,
            "rematchId": self.rematch_id,
            "seats": [
                {"playerId": seat.player.id, "secret": seat.secret,
                 "history": seat.history}
                for seat in self.seats
            ],
        }

    @classmethod
    def from_record(cls, duel_id, record, find_player):
        # Duels saved before there were difficulties are normal ones.
        difficulty = rules.DIFFICULTIES[record.get("difficulty", "normal")]
        seats = []
        for saved in record["seats"]:
            seat = Seat(find_player(saved["playerId"]), difficulty)
            if saved["secret"] is not None:
                seat.secret = tuple(saved["secret"])
            seat.history = [(tuple(guess), exact, partial)
                            for guess, exact, partial in saved["history"]]
            seats.append(seat)
        # Duels saved before there were private duels have no code.
        duel = cls(duel_id, seats[HOST].player, difficulty, record.get("code"))
        duel.seats = seats
        duel.status = record["status"]
        duel.turn = record["turn"]
        if record["winner"] is not None:
            duel.winner = find_player(record["winner"])
        # Duels saved before players could give up have no such entry.
        if record.get("forfeitedBy") is not None:
            duel.forfeited_by = find_player(record["forfeitedBy"])
        # Duels saved before there were rematches have no such entry.
        duel.rematch_id = record.get("rematchId")
        return duel

    @property
    def turn_player_id(self):
        return None if self.turn is None else self.seats[self.turn].player.id


# The views below are the only way duel data leaves this module, so that no
# secret can be revealed before the duel is finished.

def _feedback(exact, partial):
    return {"exact": exact, "partial": partial}


def _state_view(duel):
    view = {
        "id": duel.id,
        "status": duel.status,
        "players": [
            {
                "playerId": seat.player.id,
                "name": seat.player.name,
                "secretSet": seat.secret is not None,
                "guesses": [
                    {"guess": list(guess), "feedback": _feedback(exact, partial)}
                    for guess, exact, partial in seat.history
                ],
            }
            for seat in duel.seats
        ],
        "turn": duel.turn_player_id,
        "winner": duel.winner.id if duel.winner else None,
        "draw": duel.status == FINISHED and duel.winner is None,
        "forfeitedBy": duel.forfeited_by.id if duel.forfeited_by else None,
        "rematchId": duel.rematch_id,
        "private": duel.private,
        "code": duel.code,
        "difficulty": duel.difficulty.name,
        "maxGuesses": duel.difficulty.max_guesses,
    }
    if duel.status == FINISHED:
        # After a forfeit, one or both secrets may never have been set.
        view["secrets"] = {s.player.id: list(s.secret)
                           for s in duel.seats if s.secret is not None}
    return view


class DuelStore:
    """Thread-safe: one lock covers every read and change of any duel."""

    def __init__(self, database, players):
        self._database = database
        self._lock = threading.Lock()
        self._duels = {
            duel_id: Duel.from_record(duel_id, record, players.get)
            for duel_id, record in database.load("duel")}

    def create(self, host, difficulty, private):
        with self._lock:
            if host.deleted:
                raise PlayerDeleted
            code = self._new_code() if private else None
            duel = Duel(uuid.uuid4().hex, host, difficulty, code)
            self._save(duel)
            return _state_view(duel)

    def lobby(self):
        with self._lock:
            return [
                {"id": duel.id,
                 "host": {"playerId": duel.seats[HOST].player.id,
                          "name": duel.seats[HOST].player.name},
                 "difficulty": duel.difficulty.name}
                for duel in self._duels.values()
                if duel.status == WAITING and not duel.private
            ]

    def of_player(self, player):
        """The state of every duel this player is in, oldest first."""
        with self._lock:
            return [
                _state_view(duel) for duel in self._duels.values()
                if any(seat.player == player for seat in duel.seats)
            ]

    def stats(self, player):
        """How this player's finished duels went."""
        with self._lock:
            record = self._records().get(player, Counter())
        won, lost, drawn = record["won"], record["lost"], record["drawn"]
        return {"played": won + lost + drawn,
                "won": won, "lost": lost, "drawn": drawn}

    def leaderboard(self):
        """The best account holders with at least one win, best first."""
        with self._lock:
            leaders = sorted(
                ((player, record)
                 for player, record in self._records().items()
                 if player.account and record["won"]),
                key=lambda entry: (-entry[1]["won"], entry[1]["lost"],
                                   entry[0].name.casefold()))
            return [
                {"playerId": player.id, "name": player.name,
                 "won": record["won"], "lost": record["lost"],
                 "drawn": record["drawn"]}
                for player, record in leaders[:LEADERBOARD_SIZE]
            ]

    def _records(self):
        """Won, lost and drawn counts of everyone with a finished duel.

        The caller must hold the lock.
        """
        records = defaultdict(Counter)
        for duel in self._duels.values():
            if duel.status != FINISHED:
                continue
            for seat in duel.seats:
                if duel.winner is None:
                    result = "drawn"
                elif duel.winner == seat.player:
                    result = "won"
                else:
                    result = "lost"
                records[seat.player][result] += 1
        return records

    def state(self, duel_id, player):
        with self._lock:
            duel = self._find(duel_id)
            duel.seat_of(player)
            return _state_view(duel)

    def join(self, duel_id, player):
        with self._lock:
            if self._find(duel_id).private:
                raise PrivateDuel
            return self._join(duel_id, player)

    def join_by_code(self, code, player):
        """Join the private duel with this code, in any letter case."""
        with self._lock:
            return self._join(self._id_with_code(code), player)

    def set_secret(self, duel_id, player, value):
        with self._lock:
            duel = self._draft(duel_id)
            duel.set_secret(player, value)
            self._save(duel)
            return _state_view(duel)

    def guess(self, duel_id, player, value):
        with self._lock:
            duel = self._draft(duel_id)
            exact, partial = duel.guess(player, value)
            self._save(duel)
            return {
                "feedback": _feedback(exact, partial),
                "status": duel.status,
                "turn": duel.turn_player_id,
                "guessesLeft": duel.seats[duel.seat_of(player)].guesses_left,
            }

    def forfeit(self, duel_id, player):
        with self._lock:
            duel = self._draft(duel_id)
            duel.forfeit(player)
            self._save(duel)
            return _state_view(duel)

    def rematch(self, duel_id, player):
        """Return (created, state) for this duel's one rematch."""
        with self._lock:
            duel = self._draft(duel_id)
            duel.seat_of(player)
            if duel.rematch_id is not None:
                return False, _state_view(self._find(duel.rematch_id))
            rematch = duel.rematch(
                self._new_code() if duel.private else None)
            # Together, so the old duel and its rematch never disagree.
            self._save(duel, rematch)
            return True, _state_view(rematch)

    def remove_player(self, player, commit):
        """Drop the player's waiting duels and forfeit their unfinished ones.

        `commit(save, delete)` saves these changes along with the deletion of
        the player, so that neither can happen without the other.
        """
        with self._lock:
            removed, forfeited = [], []
            for duel in self._duels.values():
                if all(seat.player != player for seat in duel.seats):
                    continue
                if duel.status == WAITING:
                    removed.append(duel.id)
                elif duel.status != FINISHED:
                    draft = copy.deepcopy(duel)
                    draft.forfeit(player)
                    forfeited.append(draft)
            commit([("duel", duel.id, duel.to_record()) for duel in forfeited],
                   [("duel", duel_id) for duel_id in removed])
            for duel in forfeited:
                self._duels[duel.id] = duel
            for duel_id in removed:
                del self._duels[duel_id]

    def _join(self, duel_id, player):
        """The caller must hold the lock."""
        if player.deleted:
            raise PlayerDeleted
        duel = self._draft(duel_id)
        duel.join(player)
        self._save(duel)
        return _state_view(duel)

    def _id_with_code(self, code):
        """The caller must hold the lock."""
        # Only ASCII: some other letters turn into ASCII ones in upper case.
        if isinstance(code, str) and code.isascii():
            wanted = code.upper()
            for duel in self._duels.values():
                if duel.code == wanted:
                    return duel.id
        raise DuelNotFound

    def _new_code(self):
        """A code no duel has yet. The caller must hold the lock."""
        taken = {duel.code for duel in self._duels.values()}
        while True:
            code = "".join(
                secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in taken:
                return code

    def _draft(self, duel_id):
        """A copy to change, so a failed save leaves the duel as it was."""
        return copy.deepcopy(self._find(duel_id))

    def _save(self, *duels):
        """Save all of these duels, or none."""
        self._database.save(
            *(("duel", duel.id, duel.to_record()) for duel in duels))
        for duel in duels:
            self._duels[duel.id] = duel

    def _find(self, duel_id):
        try:
            return self._duels[duel_id]
        except KeyError:
            raise DuelNotFound from None
