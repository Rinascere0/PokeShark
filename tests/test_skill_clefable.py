"""The skills of 皮可西 (clefable): 天然 and 魔守."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import Router, SkillCase


class TianranTests(SkillCase):
    def test_damage_from_another_is_fixed_to_one(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 3, Router(), kind=DamageKind.KILL, card_id=self.cards(engine, "AI1")[0])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "皮可西发动天然，伤害固定为1。", "皮可西受到关羽造成的1点杀伤害，体力降至2。")

    def test_damage_it_deals_is_fixed_to_one(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 3, Router(), kind=DamageKind.KILL, card_id=self.cards(engine, "P1")[0])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "皮可西发动天然，伤害固定为1。", "关羽受到皮可西造成的1点杀伤害，体力降至3。")

    def test_damage_with_no_source_or_its_own_is_left_as_it_is(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, None, "P1", 1, Router(), kind=DamageKind.KILL)
        self.harm(engine, "P1", "P1", 1, Router(), kind=DamageKind.KILL)
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.said(engine, "发动天然"), 0)
        self.told(engine, mark, "皮可西受到无来源造成的1点杀伤害，体力降至2。", "皮可西受到皮可西造成的1点杀伤害，体力降至1。")


class MoshouTests(SkillCase):
    def test_damage_of_anything_but_a_kill_or_a_duel_is_prevented(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        for kind in (DamageKind.SKILL, DamageKind.BARBARIANS, DamageKind.ARROWS, DamageKind.LIGHTNING):
            self.harm(engine, "AI1", "P1", 2, Router(), kind=kind)
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.lines(engine, mark), ["皮可西发动天然，伤害固定为1。", "皮可西的【魔守】防止了这次伤害。"] * 4)

    def test_the_damage_of_a_kill_and_of_a_duel_goes_through(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router(), kind=DamageKind.KILL)
        self.harm(engine, "AI1", "P1", 2, Router(), kind=DamageKind.DUEL)
        self.assertEqual(self.hp(engine, "P1"), 1)                          # one each: 天然 fixed them
        self.assertEqual(self.said(engine, "【魔守】防止了这次伤害"), 0)
        self.told(engine, mark, "皮可西发动天然，伤害固定为1。", "皮可西受到关羽造成的1点杀伤害，体力降至2。",
                   "皮可西发动天然，伤害固定为1。", "皮可西受到关羽造成的1点决斗伤害，体力降至1。")
