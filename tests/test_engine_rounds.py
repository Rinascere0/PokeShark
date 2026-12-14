"""The round (the design draft's 1.1: one cycle of the fixed seating, normal turns only -- an extra turn does
not advance it) and the skills that count by it (``每轮限 N 次``): the scope ``"round"`` of the uses bookkeeping,
``limit_times`` how often a scope allows.

Every value is what a probe printed (``/tmp/round_probe.py``), never what was reasoned.  No skill of today's
tables counts by the round, so no recorded game changes; a scene's game is laid out directly at its third turn,
so its ``round_number`` is still 0 until a real turn begins.
"""
from __future__ import annotations

import unittest

from pokeshark.engine.skills.base import Skill
from tests.skill_case import Router, scene

import tests.skill_case as sc


class RoundsTests(unittest.TestCase):
    """The counter: once per cycle of the seating."""

    def test_a_scene_starts_roundless_and_each_cycle_advances_it_once(self) -> None:
        engine = scene(("guanyu", "caocao"))
        self.assertEqual((engine.state.round_number, engine.state.turn_number), (0, 3))
        sc.finish_turn(engine, Router())                    # P1's play ends; AI1's whole turn runs; P1 begins again
        self.assertEqual((engine.state.round_number, engine.state.turn_number, engine.state.current_player_id),
                         (1, 5, "P1"))
        sc.finish_turn(engine, Router())
        self.assertEqual((engine.state.round_number, engine.state.turn_number), (2, 7))

    def test_an_extra_turn_does_not_advance_the_round(self) -> None:
        engine = scene(("guanyu", "caocao"))
        sc.finish_turn(engine, Router())                    # round 1, P1's turn again
        sc.finish_turn(engine, Router())                    # round 2
        sc.finish_turn(engine, Router())                    # round 3
        sc.finish_turn(engine, Router())                    # round 4, P1's turn (the head of the row)
        self.assertEqual((engine.state.round_number, engine.state.current_player_id), (4, "P1"))
        engine._extra_turns.append("P1")                    # a skill granted one more turn (忍气, 猛火)
        sc.finish_turn(engine, Router())
        self.assertEqual((engine.state.round_number, engine.state.turn_number), (4, 12))
        sc.finish_turn(engine, Router())
        self.assertEqual((engine.state.round_number, engine.state.turn_number), (5, 14))


class Twice(Skill):
    """A probe skill: twice a round."""

    id = "probe.twice"
    kind = "common"
    limit = "round"
    limit_times = 2

    def ready(self, g, player_id) -> bool:
        return True


class RoundScopeTests(unittest.TestCase):
    """The uses bookkeeping counts by the round, as often as ``limit_times`` allows."""

    def test_twice_a_round_then_blocked_until_the_next(self) -> None:
        engine = scene(("guanyu", "caocao"))
        twice = Twice()
        engine.count_use("P1", "probe.twice", "round")
        engine.count_use("P1", "probe.twice", "round")
        self.assertEqual(engine.times_used("P1", "probe.twice", "round"), 2)
        self.assertFalse(engine.may_use("P1", twice))
        engine.count_use("P1", "probe.twice", "round")
        self.assertFalse(engine.may_use("P1", twice))
        sc.finish_turn(engine, Router())
        sc.finish_turn(engine, Router())
        self.assertTrue(engine.may_use("P1", twice))
        self.assertEqual(engine.round_number(), 2)

    def test_once_a_round_by_default(self) -> None:
        engine = scene(("guanyu", "caocao"))

        class Once(Skill):
            id = "probe.once"
            kind = "common"
            limit = "round"

            def ready(self, g, player_id) -> bool:
                return True

        once = Once()
        self.assertTrue(engine.may_use("P1", once))
        engine.count_use("P1", "probe.once", "round")
        self.assertFalse(engine.may_use("P1", once))
        self.assertEqual(Once().limit_times, 1)

    def test_an_unknown_scope_is_an_error(self) -> None:
        engine = scene(("guanyu", "caocao"))
        with self.assertRaises(ValueError):
            engine._scope_key("week")
