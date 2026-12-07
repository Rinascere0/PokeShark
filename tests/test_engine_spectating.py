"""After the player has died and watches on, each turn is the next player's.

Upstream asked whether to keep watching before the turn passed on, so the player whose turn had just
ended took the next one too: once in a game the computer plays out on its own, and over and over when a
person watches turn by turn (the one who was taking a turn then took them all).
"""
from __future__ import annotations

import unittest

from pokeshark.data.modes import Identity
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.state import GamePhase
from pokeshark.table import SPECTATE, Table, TableSetup
from tests.scripted_player import ScriptedPlayer
from tests.test_stage2_rules import make_engine

SEED = 20261207


def starters(table: Table) -> list[str]:
    """Who began each turn of the game so far, in order."""
    return [event["text"][:-len("的回合开始。")] for event in table.events()
            if event["kind"] == "log" and event["text"].endswith("的回合开始。")]


def game_where_the_player_dies() -> tuple[Table, ScriptedPlayer]:
    """A five-player game stopped where the player, dead, is first asked whether to watch on."""
    for seed in range(SEED, SEED + 40):
        table = Table(TableSetup(mode="five_player_identity", seed=seed))
        player = ScriptedPlayer(seed=seed)
        transition = table.start()
        while transition.request is not None and transition.request.kind != SPECTATE:
            transition = table.step(transition.request.id, player.decide(transition.request))
        if transition.request is not None:
            return table, player
    raise AssertionError("no game among the seeds where the player dies and the game goes on")


class WatchingAfterDeathTests(unittest.TestCase):
    def test_the_turn_passes_on_before_the_dead_player_is_asked_to_watch(self) -> None:
        engine = make_engine("five_player_identity", "caocao", identity=Identity.REBEL)
        engine._player("P1").alive = False
        engine.state.current_player_id = "AI2"           # the turn about to be played is AI2's
        engine.state.phase = GamePhase.END
        engine._drive(engine._continue_until_human())
        self.assertTrue(engine.spectator_waiting)
        self.assertEqual(engine.state.current_player_id, "AI3", "AI2's turn is over: the next one is AI3's")
        # every turn asked for is the next living player's; the dead player's place is skipped
        asked = []
        for _ in range(4):
            self.assertTrue(engine.spectator_waiting)
            engine.continue_spectator()
            asked.append(engine.state.current_player_id)
        self.assertEqual(asked, ["AI4", "AI1", "AI2", "AI3"])

    def test_watching_turn_by_turn_shows_the_game_the_computer_plays_in_one_go(self) -> None:
        turn_by_turn, _player = game_where_the_player_dies()
        in_one_go = Table.replay(turn_by_turn.record)    # the same game, stopped at the same place
        while turn_by_turn.pending is not None:
            self.assertEqual(turn_by_turn.pending.kind, SPECTATE)
            turn_by_turn.step(turn_by_turn.pending.id, {"type": "next"})
        in_one_go.step(in_one_go.pending.id, {"type": "skip"})
        self.assertEqual(turn_by_turn.result, in_one_go.result)
        self.assertEqual([event["text"] for event in turn_by_turn.events()],
                         [event["text"] for event in in_one_go.events()])
        who = starters(turn_by_turn)
        self.assertGreater(len(who), 5)
        for first, second in zip(who, who[1:]):
            self.assertNotEqual(first, second, f"{first} took two turns in a row")


if __name__ == "__main__":
    unittest.main()
