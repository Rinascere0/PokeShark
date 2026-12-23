"""The skill of 妖火红狐 (delphox): 魔术, which plunders the gear of what its damage hurt."""

from __future__ import annotations

from tests.skill_case import FIRST, YES, Router, SkillCase

FIVE = ("delphox", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 is the one the hero's damage lands on."""


class MoshuTests(SkillCase):
    def test_the_hero_stands_at_four(self) -> None:
        engine = self.scene(FIVE)
        self.assertEqual(self.hp(engine, "P1"), 4)

    def test_it_takes_a_card_of_the_target_s_equipment(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "dilu")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"moshu:card": FIRST})                           # the gear is the question; without any the hand is asked
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "moshu:card")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), self.kinds(engine, "AI1", equipment=True)),
                         (3, ["dilu"], ["tao"]))
        self.told(engine, mark, "关羽受到妖火红狐造成的1点技能伤害，体力降至3。",
                  "妖火红狐发动魔术，魔术：获得关羽装备区的牌。")

    def test_without_gear_it_discards_a_hand_card_at_random(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "sha", "shan")
        mark = len(self.texts(engine))
        route = Router({"moshu": YES})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "moshu")])
        self.assertEqual((len(self.kinds(engine, "AI1")), self.kinds(engine, "P1")), (2, []))
        self.told(engine, mark, "妖火红狐发动魔术，魔术：弃置关羽的一张手牌。", "妖火红狐发动魔术，弃置【闪】。")

    def test_a_decline_leaves_the_target_as_it_is(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "dilu")
        route = Router()
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "moshu:card")])
        self.assertEqual((self.kinds(engine, "AI1", equipment=True), self.kinds(engine, "P1")), (["dilu"], []))
