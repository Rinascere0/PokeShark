"""The skills of 怪力 (machamp): 爆裂 wrecks one area of what its 杀 hurt; 无防 makes the first blow unanswerable."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase

FIVE = ("machamp", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 within reach of the hero's 杀."""


class WufangTests(SkillCase):
    def test_the_first_damage_card_of_a_phase_is_unanswerable(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie")])      # 关羽's 闪 is not even asked, and stays
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["shan"]))
        self.told(engine, mark, "怪力使用【杀】。", "关羽受到怪力造成的1点杀伤害，体力降至3。")

    def test_a_duel_as_the_first_damage_card_is_unanswerable(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "duel")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.play(engine, self.duel_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.kinds(engine, "AI1")), (3, 4, ["sha"]))
        self.told(engine, mark, "关羽不可响应此牌，未能打出【杀】。", "关羽受到怪力造成的1点决斗伤害，体力降至3。")

    def test_a_second_damage_card_of_the_phase_is_answerable(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "duel")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"AI1:duel_kill": FIRST})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.play(engine, self.duel_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, 3, []))
        self.told(engine, mark, "关羽为决斗打出第1张【杀】。", "怪力未能打出【杀】，受到关羽造成的1点伤害。",
                   "怪力受到关羽造成的1点决斗伤害，体力降至3。")

    def test_the_hero_cannot_answer_another_s_kill(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "shan")
        mark = len(self.texts(engine))
        route = Router({"P1:flash": FIRST})
        self.drive(engine, engine.use_as("AI1", "sha", (), ("P1",)), route)
        self.assertEqual(self.asked(route), [])                      # the 闪 is not asked, and stays
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "P1")), (3, ["shan"]))
        self.told(engine, mark, "怪力受到关羽造成的1点杀伤害，体力降至3。")

    def kill_at(self, engine, seat_target):
        return next(item for item in self.action_ids(engine) if "kill" in item and item.endswith(":" + seat_target))

    def duel_at(self, engine, seat_target):
        return next(item for item in self.action_ids(engine) if "duel" in item and item.endswith(":" + seat_target))


class BaolieTests(SkillCase):
    def test_the_hand_area_at_random_up_to_two(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan", "tao", "sha")
        mark = len(self.texts(engine))
        route = Router({"baolie": "yes"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["tao"]))
        self.told(engine, mark, "怪力发动爆裂，爆裂：随机弃置关羽的2张手牌。", "怪力发动爆裂，弃置【闪】、【杀】。")

    def test_one_area_is_taken_without_an_ask(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "frost_sword")
        mark = len(self.texts(engine))
        route = Router({"baolie": "yes", "baolie:which": FIRST})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie"), ("P1", "baolie:which")])
        self.assertEqual((self.kinds(engine, "AI1"), self.kinds(engine, "AI1", equipment=True)), ([], []))
        self.told(engine, mark, "怪力发动爆裂，爆裂：弃置关羽的1张牌。", "怪力发动爆裂，弃置【寒冰剑】。")

    def test_one_of_many_areas_is_chosen(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        self.equip(engine, "AI1", "frost_sword")
        mark = len(self.texts(engine))
        route = Router({"baolie": "yes", "baolie:area": "hand"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie"), ("P1", "baolie:area")])
        self.assertEqual((self.kinds(engine, "AI1"), self.kinds(engine, "AI1", equipment=True)), ([], ["frost_sword"]))
        self.told(engine, mark, "怪力发动爆裂，爆裂：随机弃置关羽的1张手牌。", "怪力发动爆裂，弃置【闪】。")

    def test_once_a_turn(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "sha")
        self.equip(engine, "P1", "crossbow")                         # the kills have no limit, 爆裂 has
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI3")
        self.give(engine, "AI1", "tao")
        self.give(engine, "AI3", "shan")
        route = Router({"baolie": "yes", "baolie:area": FIRST})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual((self.asked(route), self.kinds(engine, "AI1")), ([("P1", "baolie")], []))
        self.play(engine, self.kill_at(engine, "AI3"), route)
        self.assertEqual(self.asked(route), [("P1", "baolie"), ("AI3", "flash")])   # no second 爆裂 ask
        self.assertEqual((self.hp(engine, "AI3"), self.kinds(engine, "AI3")), (3, ["shan"]))

    def kill_at(self, engine, seat_target):
        return next(item for item in self.action_ids(engine) if "kill" in item and item.endswith(":" + seat_target))
