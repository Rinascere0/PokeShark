"""A player who dies in their own play phase does not hold the table.

Upstream's engine stopped there with nothing pending when the human died this way and the game
went on: no prompt, no turn to play, and ``continue_spectator`` does nothing.  The turn now ends
and the next one begins, as it always did for a computer player who died the same way.
"""
from __future__ import annotations

import unittest

from pokeshark.data.cards import CARD_BY_ID
from pokeshark.data.modes import Identity
from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.state import Visibility
from tests.test_stage2_rules import PassAI, make_engine, put_hand


def rebel_table(hero_id: str, *, presentation: bool = False) -> GameEngine:
    """A five-player game at the human rebel's play phase: their death does not end the game."""
    engine = make_engine("five_player_identity", hero_id, identity=Identity.REBEL)
    player = engine._player("P1")
    player.hp = 1
    for card_id in tuple(engine.state.zones[player.hand_zone_id].card_ids):
        kind_id = CARD_BY_ID[engine.state.cards[card_id].definition_id].kind_id
        if kind_id == "tao" or kind_id == "sha":
            engine._move(card_id, "discard_pile", owner_id=None, controller_id=None, visibility=Visibility.PUBLIC)
    engine.presentation_enabled = presentation
    return engine


class KillAI(PassAI):
    """Plays a Kill when asked for one; passes everything else."""

    def choose_option(self, view, request):
        if request.kind == "duel_kill":
            return next((option.choice_id for option in request.options if option.category == "kill"), "pass")
        return super().choose_option(view, request)


def start_duel(engine: GameEngine) -> None:
    """The human plays a Duel on AI1, who answers it with a Kill."""
    duel_card = put_hand(engine, "P1", "duel")
    put_hand(engine, "P1", "sha")
    put_hand(engine, "AI1", "sha")
    engine.ai_by_player["AI1"] = KillAI()
    action = next(item for item in engine.available_actions("P1")
                  if item.intent.card_id == duel_card and item.intent.target_ids == ("AI1",))
    engine.submit_action(action.intent)


def answer_prompts_until(engine: GameEngine, kind: str):
    """The human passes every prompt until the one of ``kind`` comes (or there is none left to answer)."""
    while engine.pending_request is not None and engine.pending_request.kind != kind:
        engine.answer_prompt("pass")
    return engine.pending_request


class DiesInOwnPlayPhaseTests(unittest.TestCase):
    def assert_table_moved_on(self, engine: GameEngine) -> None:
        # the cues of the draw and the discard (2026-12-18) are pauses of their own: what is left of the turn stops
        # at each of them until it is acknowledged
        for _ in range(64):
            if not engine.display_waiting:
                break
            engine.resume_display()
        player = engine._player("P1")
        self.assertFalse(player.alive)
        self.assertFalse(engine.finished, "a rebel's death does not end a five-player game")
        self.assertIsNone(engine.pending_request)
        self.assertIsNone(engine._generator)
        self.assertFalse(engine.is_human_turn)
        self.assertNotEqual(engine.state.current_player_id, "P1", "the dead player's turn must end")
        self.assertTrue(engine.spectator_waiting or engine.display_waiting)
        self.assertTrue(any("阵亡" in log.text for log in engine.logs))

    def test_the_turn_goes_on_after_the_player_dies_from_their_own_action(self) -> None:
        engine = rebel_table("huanggai")
        engine.submit_action(ActionIntent("P1", skill_id="kurou"))
        self.assert_table_moved_on(engine)
        self.assertTrue(engine.spectator_waiting)

    def test_the_turn_goes_on_after_the_player_dies_answering_a_prompt_of_their_own_action(self) -> None:
        engine = rebel_table("zhangfei")
        start_duel(engine)
        # the target played a Kill; the player is asked for one and has it, but declines
        request = answer_prompts_until(engine, "duel_kill")
        self.assertIsNotNone(request)
        self.assertEqual((request.player_id, request.kind), ("P1", "duel_kill"))
        self.assertTrue(any(option.category == "kill" for option in request.options))
        engine.answer_prompt("pass")
        self.assert_table_moved_on(engine)

    def test_the_turn_goes_on_when_the_end_of_the_action_is_shown_and_then_acknowledged(self) -> None:
        engine = rebel_table("zhangfei", presentation=True)
        start_duel(engine)
        while True:
            if engine.display_waiting:
                cue = engine.presentation_event
                if cue is not None and cue.kind == "result" and not engine._player("P1").alive:
                    break
                engine.resume_display()
            elif engine.pending_request is not None:
                request = engine.pending_request
                self.assertEqual(request.player_id, "P1")
                engine.answer_prompt("pass")
            else:
                self.fail("the engine stopped with nothing pending")
        # the action is over and the player is dead, but the table still says it is their play phase
        self.assertFalse(engine.spectator_waiting)
        self.assertEqual(engine.state.current_player_id, "P1")
        engine.resume_display()
        self.assert_table_moved_on(engine)

    def test_in_the_two_sided_modes_the_death_ends_the_game_as_before(self) -> None:
        for mode_id, result in (("duel", "opposing_side_win"), ("two_heroes", "peasant_side_win")):
            # in the doudizhu mode the person's seat is the scene's landlord (make_engine): its death gives the
            # peasants the game
            with self.subTest(mode=mode_id):
                engine = make_engine(mode_id, "huanggai")
                player = engine._player("P1")
                player.hp = 1
                for card_id in tuple(engine.state.zones[player.hand_zone_id].card_ids):
                    # the 军争 deck (2026-12-23): the 酒 saves its holder's dying hour as the 桃 does -- nothing may
                    if CARD_BY_ID[engine.state.cards[card_id].definition_id].kind_id in {"tao", "jiu"}:
                        engine._move(card_id, "discard_pile", owner_id=None, controller_id=None,
                                     visibility=Visibility.PUBLIC)
                engine.submit_action(ActionIntent("P1", skill_id="kurou"))
                self.assertTrue(engine.finished)
                self.assertEqual((engine.state.result, engine.player_outcome), (result, "loss"))


if __name__ == "__main__":
    unittest.main()
