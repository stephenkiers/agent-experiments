"""Holds and saves the duels, and describes them as the contract's JSON shapes."""

import copy
import secrets
import string
import threading
import uuid
from dataclasses import asdict, dataclass

from .duel import FINISHED, WAITING, Conflict, Duel
from .game import NORMAL
from .players import Unauthorised, UnknownPlayer

LEADERBOARD_SIZE = 10
CODE_ALPHABET = string.ascii_uppercase + string.digits
CODE_LENGTH = 6


class UnknownDuel(Exception):
    pass


class NotYourDuel(Exception):
    pass


class PrivateDuel(Exception):
    pass


@dataclass
class Tally:
    """How one player's finished duels turned out."""

    won: int = 0
    lost: int = 0
    drawn: int = 0

    @property
    def played(self):
        return self.won + self.lost + self.drawn


class DuelService:
    """Callers are Player objects, already authenticated."""

    def __init__(self, store, players):
        self._store = store
        self._players = players
        # Oldest first.
        self._duels = {i: Duel.from_data(d) for i, d in store.load("duel").items()}
        # One lock for all duels: each operation is tiny.
        self._lock = threading.Lock()

    def create(self, player, rules=NORMAL, private=False):
        with self._lock:
            self._check_present(player)
            duel_id = uuid.uuid4().hex
            duel = Duel(player.id, rules, self._new_code() if private else None)
            self._save(duel_id, duel)
            return self._state(duel_id, duel)

    def lobby(self):
        with self._lock:
            return {
                "duels": [
                    {
                        "id": duel_id,
                        "host": self._describe(duel.host),
                        "difficulty": duel.rules.difficulty,
                    }
                    for duel_id, duel in self._duels.items()
                    if duel.status == WAITING and not duel.private
                ]
            }

    def mine(self, player):
        with self._lock:
            return {
                "duels": [
                    self._state(duel_id, duel)
                    for duel_id, duel in self._duels.items()
                    if player.id in duel.players
                ]
            }

    def stats(self, player_id):
        """Count the player's finished duels, or raise UnknownPlayer."""
        player = self._players.get(player_id)
        if player.deleted:
            raise UnknownPlayer("We can't find that player.")
        described = self._describe(player_id)
        with self._lock:
            tally = self._tallies().get(player_id, Tally())
        return {**described, "played": tally.played, **asdict(tally)}

    def leaderboard(self):
        """The best players with an account who have won at least once."""
        with self._lock:
            tallies = self._tallies()
        winners = (
            (self._players.get(player_id), tally)
            for player_id, tally in tallies.items()
            if tally.won
        )
        ranked = sorted(
            ((player, tally) for player, tally in winners if player.account and not player.deleted),
            key=lambda row: (-row[1].won, row[1].lost, row[0].name.casefold()),
        )
        return {
            "leaders": [
                {"playerId": player.id, "name": player.name, **asdict(tally)}
                for player, tally in ranked[:LEADERBOARD_SIZE]
            ]
        }

    def _tallies(self):
        """Return {player id: Tally} of finished duels. The caller holds the lock.

        Counted from the duels themselves, so there is no tally to fall out of step.
        """
        tallies = {}
        for duel in self._duels.values():
            if duel.status != FINISHED:
                continue
            for player_id in duel.players:
                tally = tallies.setdefault(player_id, Tally())
                if duel.winner is None:
                    tally.drawn += 1
                elif duel.winner == player_id:
                    tally.won += 1
                else:
                    tally.lost += 1
        return tallies

    def join(self, duel_id, player):
        with self._lock:
            if self._find(duel_id).private:
                raise PrivateDuel("This duel is private. You need its code to join.")
            return self._join(duel_id, player)

    def join_by_code(self, code, player):
        with self._lock:
            # ASCII only: some other letters turn into A-Z when upper-cased.
            if isinstance(code, str) and code.isascii():
                code = code.upper()
                for duel_id, duel in self._duels.items():
                    if duel.code == code:
                        return self._join(duel_id, player)
            raise UnknownDuel("We can't find a duel with that code.")

    def _join(self, duel_id, player):
        """The caller holds the lock."""
        self._check_present(player)
        duel = copy.deepcopy(self._find(duel_id))
        duel.join(player.id)
        self._save(duel_id, duel)
        return self._state(duel_id, duel)

    def get(self, duel_id, player):
        with self._lock:
            return self._state(duel_id, self._find_own(duel_id, player))

    def set_secret(self, duel_id, player, value):
        with self._lock:
            duel = copy.deepcopy(self._find_own(duel_id, player))
            duel.set_secret(player.id, value)
            self._save(duel_id, duel)
            return self._state(duel_id, duel)

    def guess(self, duel_id, player, value):
        with self._lock:
            duel = copy.deepcopy(self._find_own(duel_id, player))
            feedback = duel.guess(player.id, value)
            self._save(duel_id, duel)
            return {
                "feedback": feedback,
                "status": duel.status,
                "turn": duel.turn,
                "guessesLeft": duel.guesses_left(player.id),
            }

    def forfeit(self, duel_id, player):
        with self._lock:
            duel = copy.deepcopy(self._find_own(duel_id, player))
            duel.forfeit(player.id)
            self._save(duel_id, duel)
            return self._state(duel_id, duel)

    def rematch(self, duel_id, player):
        """Return (whether it is new, the state of the duel's one rematch)."""
        with self._lock:
            duel = self._find_own(duel_id, player)
            if duel.rematch_id is not None:
                rematch_id = duel.rematch_id
                return False, self._state(rematch_id, self._duels[rematch_id])
            self._check_present(player)
            if any(self._players.get(p).deleted for p in duel.players):
                raise Conflict("The other player has gone, so there is no rematch.")
            duel = copy.deepcopy(duel)
            rematch_id = uuid.uuid4().hex
            code = self._new_code() if duel.private else None
            rematch = duel.rematch(rematch_id, code)
            # Together, so a kill can't leave one without the other.
            self._save_all({duel_id: duel, rematch_id: rematch})
            return True, self._state(rematch_id, rematch)

    def delete_player(self, player):
        """Delete the player's account, settling the duels they are still in.

        Waiting duels are removed and started ones are forfeited, all saved
        together with the deletion.
        """
        with self._lock:
            removed, forfeited = [], {}
            for duel_id, duel in self._duels.items():
                if player.id not in duel.players or duel.status == FINISHED:
                    continue
                if duel.status == WAITING:
                    removed.append(duel_id)
                else:
                    forfeited[duel_id] = duel = copy.deepcopy(duel)
                    duel.forfeit(player.id)
            self._players.delete(
                player.id,
                records=[("duel", i, d.to_data()) for i, d in forfeited.items()],
                deletions=[("duel", i) for i in removed],
            )
            self._duels.update(forfeited)
            for duel_id in removed:
                del self._duels[duel_id]

    def _check_present(self, player):
        """Stop a request that was under way when its player was deleted.

        The caller holds the lock.
        """
        if self._players.get(player.id).deleted:
            raise Unauthorised("Pick a name before you play.")

    def _new_code(self):
        """Return a code no duel has. The caller holds the lock."""
        taken = {duel.code for duel in self._duels.values()}
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in taken:
                return code

    def _save(self, duel_id, duel):
        self._save_all({duel_id: duel})

    def _save_all(self, duels):
        self._store.save(*(("duel", i, d.to_data()) for i, d in duels.items()))
        self._duels.update(duels)

    def _find(self, duel_id):
        try:
            return self._duels[duel_id]
        except KeyError:
            raise UnknownDuel("We can't find that duel.") from None

    def _find_own(self, duel_id, player):
        duel = self._find(duel_id)
        if player.id not in duel.players:
            raise NotYourDuel("You are not playing in this duel.")
        return duel

    def _describe(self, player_id):
        return {"playerId": player_id, "name": self._players.get(player_id).name}

    def _state(self, duel_id, duel):
        state = {
            "id": duel_id,
            "status": duel.status,
            "difficulty": duel.rules.difficulty,
            "private": duel.private,
            "code": duel.code,
            "players": [
                {
                    **self._describe(p),
                    "secretSet": p in duel.secrets,
                    "guesses": duel.guesses(p),
                }
                for p in duel.players
            ],
            "turn": duel.turn,
            "winner": duel.winner,
            "draw": duel.draw,
            "forfeitedBy": duel.forfeited_by,
            "rematchId": duel.rematch_id,
            "maxGuesses": duel.max_guesses,
        }
        # Secrets are only ever added once the duel is finished.
        if duel.status == FINISHED:
            state["secrets"] = {p: list(code) for p, code in duel.secrets.items()}
        return state
