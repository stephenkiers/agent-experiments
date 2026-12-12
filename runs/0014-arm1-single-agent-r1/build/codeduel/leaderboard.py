"""Who has won the most duels."""

from dataclasses import asdict

SIZE = 10


def leaders(players, tallies):
    """Rank those of the players who have won a duel. Returns at most SIZE.

    `tallies` is {player id: Tally}. The caller chooses who may be listed.
    """
    winners = [
        (player, tallies[player.id])
        for player in players
        if player.id in tallies and tallies[player.id].won
    ]
    winners.sort(
        key=lambda pair: (-pair[1].won, pair[1].lost, pair[0].name.casefold())
    )
    return [
        {"playerId": player.id, "name": player.name, **asdict(tally)}
        for player, tally in winners[:SIZE]
    ]
