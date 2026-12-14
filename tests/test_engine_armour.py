"""The armour beside the vigour (the design draft's 护甲, docs/HERO_DESIGN.md 1.3): damage takes it first, what
is left takes the vigour; losing vigour directly does not touch it, healing does not refill it; at the most five.

Every value here is what a probe printed (``/tmp/armour_probe.py``, ``/tmp/armour_model_probe.py``), never what
was reasoned.  No hero of today's tables has any armour, so no recorded game changes: the field is out of a
game's digest while it is zero, and the model of a seat says ``armour`` only while the seat holds any.
"""
from __future__ import annotations

import dataclasses
import unittest

from pokeshark.engine.state import ControlType, PlayerSnapshot
from pokeshark.table import Table, TableSetup
from tests.skill_case import Router, hp, scene, texts

import tests.skill_case as sc


def armour_of(engine, player_id: str) -> int:
    return engine._player(player_id).armour


class ArmourDamageTests(unittest.TestCase):
    """A hit takes the armour first."""

    def test_a_hit_of_one_is_absorbed_whole_and_said_so(self) -> None:
        engine = scene(("guanyu", "caocao"))
        engine._player("P1").armour = 2
        mark = len(texts(engine))
        sc.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual((hp(engine, "P1"), armour_of(engine, "P1")), (4, 1))
        self.assertIn("关羽受到曹操造成的1点技能伤害，护甲抵挡1点，体力降至4。", texts(engine)[mark:])

    def test_a_bigger_hit_takes_the_armour_and_the_rest_of_the_vigour(self) -> None:
        engine = scene(("guanyu", "caocao"))
        engine._player("P1").armour = 1
        mark = len(texts(engine))
        sc.harm(engine, "AI1", "P1", 3, Router())
        self.assertEqual((hp(engine, "P1"), armour_of(engine, "P1")), (2, 0))
        self.assertIn("关羽受到曹操造成的3点技能伤害，护甲抵挡1点，体力降至2。", texts(engine)[mark:])

    def test_with_no_armour_the_line_is_what_it_always_was(self) -> None:
        engine = scene(("guanyu", "caocao"))
        mark = len(texts(engine))
        sc.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(hp(engine, "P1"), 3)
        self.assertIn("关羽受到曹操造成的1点技能伤害，体力降至3。", texts(engine)[mark:])


class ArmourRulesTests(unittest.TestCase):
    """The count beside the vigour: five at the most, none below; a loss of vigour walks past it."""

    def test_it_never_goes_past_five_or_below_zero(self) -> None:
        engine = scene(("guanyu", "caocao"))
        engine.gain_armour("P1", 3)
        self.assertEqual(armour_of(engine, "P1"), 3)
        engine.gain_armour("P1", 10)
        self.assertEqual(armour_of(engine, "P1"), 5)
        engine.set_armour("P1", -2)
        self.assertEqual(armour_of(engine, "P1"), 0)
        engine.gain_armour("P1", 2)
        engine.set_armour("P1", 0)
        self.assertEqual(armour_of(engine, "P1"), 0)
        self.assertEqual([line for line in texts(engine) if "护甲变为" in line],
                         ["关羽的护甲变为3。", "关羽的护甲变为5。", "关羽的护甲变为0。", "关羽的护甲变为2。", "关羽的护甲变为0。"])

    def test_a_loss_of_vigour_walks_past_it_and_healing_does_not_refill_it(self) -> None:
        engine = scene(("guanyu", "caocao"))
        engine.gain_armour("P1", 2)
        mark = len(texts(engine))
        sc.drive(engine, engine.lose_hp("P1", 1), Router())
        self.assertEqual((hp(engine, "P1"), armour_of(engine, "P1")), (3, 2))
        self.assertIn("关羽失去1点体力（当前3）。", texts(engine)[mark:])
        mark = len(texts(engine))
        sc.drive(engine, engine.heal("P1", 1), Router())
        self.assertEqual((hp(engine, "P1"), armour_of(engine, "P1")), (4, 2))
        self.assertIn("关羽回复1点体力，当前4/4。", texts(engine)[mark:])


def _snapshot(armour: int) -> PlayerSnapshot:
    return PlayerSnapshot(player_id="p1", seat_index=0, control=ControlType.HUMAN, hero_id="caocao",
                          identity="lord", identity_public=True, hp=4, max_hp=4, alive=True,
                          hand_zone_id="p1.hand", equipment_zone_id="p1.equipment", judgment_zone_id="p1.judgment",
                          public_marks=(), armour=armour)


class ArmourSeenTests(unittest.TestCase):
    """Where a page and the records meet the armour."""

    def test_the_snapshot_carries_it_and_a_zero_one_is_out_of_the_digest(self) -> None:
        from tools.corpus import canonical
        self.assertEqual(_snapshot(2).armour, 2)
        self.assertEqual(_snapshot(0).armour, 0)
        self.assertNotIn("armour", canonical(_snapshot(0)))     # zero: out of the digest, as the recorded games were made
        self.assertIn("armour", canonical(_snapshot(2)))        # non-zero: in it

    def test_the_model_says_armour_only_while_the_seat_holds_any(self) -> None:
        from pokeshark.presenter import Theme, game_view
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=20261207),
                      presentation=True, pace=lambda kind: 1)
        theme = Theme.load()
        table.start()
        table._engine._player("P1").armour = 2
        after, model = 0, None
        for _ in range(6):
            model = game_view(table, theme, after=after)
            after = model["seq"]
        mine = next(seat for seat in model["seats"] if seat["id"] == "P1")
        other = next(seat for seat in model["seats"] if seat["id"] == "AI1")
        self.assertEqual(mine["armour"], 2)
        self.assertNotIn("armour", other)
        view = table.view("P1")                             # what a page reads says it either way
        self.assertEqual({seat["id"]: seat.get("armour") for seat in view["seats"]}, {"P1": 2, "AI1": 0})

    def test_the_snapshot_field_is_a_digest_default_one(self) -> None:
        rule = {f.name: f.metadata.get("digest") for f in dataclasses.fields(PlayerSnapshot)}["armour"]
        self.assertEqual(rule, "default")


# the values above are the probe's; the model test needs a table, the rest only the engine
