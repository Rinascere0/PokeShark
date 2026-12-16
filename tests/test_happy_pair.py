"""The 欢乐成双 mode (happy_pair): two pairs of team-mates, the first and the fourth seat against the second and
the third.  What the mode lays (the teams are public and fixed by seat, the fourth seat begins with five cards, the
first turn draws one fewer), its two first-round rules (the fourth seat holds 飞扬 for the round's own turn only;
when one of a pair dies the other draws one), who wins when whom dies, and a whole game to its end."""

from __future__ import annotations

import unittest

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.table import Table, TableSetup

PAIR = "happy_pair"


class PassAI:
    """A seat that plays nothing: the engine's own prompts answer themselves by their first option (the pass where
    there is one -- the fourth seat is asked its 飞扬 question, whose answer is a pass).  The questions it was asked
    stand in ``asked``: a seat of the computer is answered by the engine itself, so a test reads the record."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def choose_action(self, view, actions):
        return None

    def choose_option(self, view, request):
        self.asked.append((request.player_id, request.kind))
        return next((option.choice_id for option in request.options if option.category == "pass"),
                    request.options[0].choice_id)


def pair_engine(seed: int = 917, ai: PassAI | None = None) -> GameEngine:
    roster = resolve_roster(mode_id=PAIR, player_hero_id="caocao", seed=seed)
    return GameEngine(create_match(roster), ai=ai or PassAI())


class PairDealTests(unittest.TestCase):
    def test_the_pairs_sit_at_the_first_and_fourth_and_the_second_and_third_seats(self) -> None:
        engine = pair_engine()
        by_seat = sorted(engine.state.players, key=lambda player: player.seat_index)
        self.assertEqual([player.player_id for player in by_seat], ["P1", "AI1", "AI2", "AI3"])
        self.assertEqual([player.identity for player in by_seat],
                         ["player_side", "ai_side", "ai_side", "player_side"])
        self.assertTrue(all(player.identity_public for player in engine.state.players))
        self.assertEqual(engine.state.current_player_id, "P1")     # the first seat opens
        self.assertTrue(all(player.max_hp == HERO_BY_ID[player.hero_id].base_hp
                            for player in engine.state.players))   # no seat carries a vigour bonus
        hands = [len(engine._zone(player.hand_zone_id).card_ids) for player in by_seat]
        self.assertEqual(hands, [4, 4, 4, 5])                          # the fourth seat begins with five cards

    def test_an_identity_in_the_pair_mode_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Table(TableSetup(mode=PAIR, difficulty="simple", hero="caocao", identity="lord", seed=1))


class FirstTurnTests(unittest.TestCase):
    def test_the_first_turns_draw_phase_draws_one_fewer(self) -> None:
        engine = pair_engine(seed=20261221)
        engine.start()
        mine = engine._player("P1")
        self.assertEqual((engine.state.turn_number, engine.state.round_number), (1, 1))
        self.assertEqual(len(engine._zone(mine.hand_zone_id).card_ids), 5)   # four dealt, one drawn (two on other days)


class FeiyangTests(unittest.TestCase):
    def setUp(self) -> None:
        from tests.test_stage2_rules import set_hero
        self.engine = pair_engine(ai=PassAI())
        for player in self.engine.state.players:               # heroes without a preparation ask of their own
            if player.hero_id != "caocao":
                set_hero(self.engine, player.player_id, "caocao")
        self.fourth = self.engine._player("AI3")
        self.engine.state.current_player_id = "AI3"

    def test_the_fourth_seat_gains_feiyang_at_its_first_preparation_and_loses_it_at_the_turns_end(self) -> None:
        self.engine.state.round_number = 1
        self.engine.state.turn_number = 4
        self.assertNotIn("feiyang", self.engine.skills_of("AI3"))
        list(self.engine._preparation_skills(self.fourth))
        self.assertIn("feiyang", self.engine.skills_of("AI3"))
        self.assertTrue(any("获得【飞扬】" in line.text for line in self.engine.logs))
        self.engine._end_turn(self.fourth)
        self.assertNotIn("feiyang", self.engine.skills_of("AI3"))
        self.assertTrue(any("不再拥有【飞扬】" in line.text for line in self.engine.logs))

    def test_the_grant_is_the_first_rounds_alone(self) -> None:
        self.engine.state.round_number = 2
        self.engine.state.turn_number = 8
        list(self.engine._preparation_skills(self.fourth))
        self.assertNotIn("feiyang", self.engine.skills_of("AI3"))

    def test_the_judgment_clearing_ask_stands_open_while_it_is_held(self) -> None:
        self.engine.state.round_number = 1
        self.engine.state.turn_number = 4
        list(self.engine._preparation_skills(self.fourth))
        delayed = next(card_id for card_id in self.engine._zone("draw_pile").card_ids
                       if self.engine._definition(card_id).kind_id == "indulgence")
        from pokeshark.engine.state import Visibility
        self.engine._move(delayed, self.fourth.judgment_zone_id, owner_id=None, controller_id=None,
                          visibility=Visibility.PUBLIC)
        list(self.engine._resolve_judgment_zone(self.fourth))   # the computer seats are answered by the engine itself
        self.assertIn(("AI3", "feiyang"), self.engine._ai_for("AI3").asked)


class PairDrawTests(unittest.TestCase):
    def setUp(self) -> None:
        from tests.test_stage2_rules import run_generator
        self.drive = run_generator

    def test_when_one_of_a_pair_dies_the_other_draws_one(self) -> None:
        engine = pair_engine()
        before = len(engine._zone("AI2.hand").card_ids)
        self.drive(engine, engine._player_dies("AI1", None))
        after = len(engine._zone("AI2.hand").card_ids)
        self.assertEqual(after, before + 1)
        self.assertIsNone(engine.state.result)                 # one of the pair down, the other fights on
        self.assertTrue(any("队友阵亡" in line.text and "摸一张牌" in line.text for line in engine.logs))

    def test_the_survivor_of_the_persons_pair_draws_one_and_the_game_goes_on(self) -> None:
        engine = pair_engine()
        before = len(engine._zone("AI3.hand").card_ids)
        self.drive(engine, engine._player_dies("P1", None))
        self.assertEqual(len(engine._zone("AI3.hand").card_ids), before + 1)
        self.assertIsNone(engine.state.result)
        self.assertEqual(engine.player_outcome, None)          # the game has not ended

    def test_where_the_pair_is_already_gone_nobody_draws_and_the_side_loses(self) -> None:
        engine = pair_engine()
        self.drive(engine, engine._player_dies("AI1", None))
        self.drive(engine, engine._player_dies("AI2", None))
        self.assertEqual((engine.state.result, engine.player_outcome), ("player_side_win", "win"))
        farewells = [line.text for line in engine.logs if "队友阵亡" in line.text]
        self.assertEqual(len(farewells), 1)                    # the first death's draw; nobody is left to draw for the second

    def test_when_the_persons_pair_falls_the_other_side_wins(self) -> None:
        engine = pair_engine()
        self.drive(engine, engine._player_dies("AI3", None))
        self.assertIsNone(engine.state.result)                 # the person still fights
        self.drive(engine, engine._player_dies("P1", None))
        self.assertEqual((engine.state.result, engine.player_outcome), ("ai_side_win", "loss"))


class PairWholeGameTests(unittest.TestCase):
    def test_a_whole_game_comes_to_an_end_by_the_rules_and_replays_to_the_same_end(self) -> None:
        def answer_for(request):
            if request is None:
                return None
            return {"present": {"type": "presented"}, "spectate": {"type": "next"}}.get(
                request.kind, {"type": "auto"})

        def play(setup):
            table = Table(setup)
            table.start()
            while table.pending is not None:
                request = table.pending
                answer = table.computer_answer() if request.kind in ("play", "prompt") else answer_for(request)
                table.step(request.id, answer, seat="P1")
            return table

        setup = TableSetup(mode=PAIR, difficulty="simple", hero="caocao", seed=20261217)
        table = play(setup)
        self.assertIsNotNone(table.result)
        self.assertEqual(table.result.data().get("end_reason"), "normal")
        again = play(setup)
        self.assertEqual(again.result.data(), table.result.data())
        replayed = Table.replay(table.record)                  # the recorded answers, played again and checked
        self.assertEqual(replayed.result.data(), table.result.data())


if __name__ == "__main__":
    unittest.main()
