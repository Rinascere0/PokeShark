"""The skills of 椰蛋树 (exeggutor): 炸蛋, the charged deemed strike; 收获, which feeds the charge from every blow."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase

FIVE = ("exeggutor", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 is the strike's target."""


class ZhadanTests(SkillCase):
    def test_three_charges_at_the_start_and_the_deemed_sha(self) -> None:
        engine = self.scene(FIVE)
        self.assertEqual((self.hp(engine, "P1"), engine.charges("P1", "zhadan")), (3, 3))
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhadan:card": "sha"})
        self.play(engine, "skill:zhadan:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "zhadan:card")])
        self.assertEqual((self.hp(engine, "AI1"), engine.charges("P1", "zhadan")), (3, 2))
        self.assertEqual([item for item in self.action_ids(engine) if "zhadan" in item], [])   # once a play phase
        self.told(engine, mark, "椰蛋树发动炸蛋，炸蛋：视为使用无距离限制的【杀】对关羽。",
                  "【杀】已锁定关羽为实际目标。", "关羽受到椰蛋树造成的1点杀伤害，体力降至3。")

    def test_the_deemed_duel_opens_the_window_of_nullification(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhadan:card": "duel"})
        self.play(engine, "skill:zhadan:AI1", route)
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1"), engine.charges("P1", "zhadan")), (3, 3, 2))
        self.told(engine, mark, "椰蛋树发动炸蛋，炸蛋：视为使用无距离限制的【决斗】对关羽。",
                  "无懈响应链结束，当前目标的锦囊效果生效。", "关羽受到椰蛋树造成的1点决斗伤害，体力降至3。")

    def test_a_charge_at_zero_heals_one(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.harm(engine, "AI1", "P1", 1, Router())
        route = Router({"zhadan:card": "sha"})
        for turn in range(3):                       # three spends, one each play phase, the hand kept empty
            self.clear_hand(engine, "P1")
            self.play(engine, "skill:zhadan:AI1", route)
            if engine.charges("P1", "zhadan") == 0:
                break
            self.finish_turn(engine, Router())
            self.clear_hand(engine, "AI1")
        self.assertEqual((engine.charges("P1", "zhadan"), self.hp(engine, "P1")), (0, 3))
        self.told(engine, len(self.texts(engine)) - 3, "椰蛋树发动炸蛋，炸蛋：蓄力降至0，回复1点体力。")


class ShouhuoTests(SkillCase):
    def test_a_dealt_damage_discards_one_and_fills_the_charge_back(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.play(engine, "skill:zhadan:AI1", Router({"zhadan:card": "sha"}))
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"shouhuo:cost": FIRST})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual((engine.charges("P1", "zhadan"), self.hand_count(engine, "P1")), (3, 1))
        self.told(engine, mark, "椰蛋树发动收获，弃置【桃】。", "椰蛋树发动收获，收获：获得1点蓄力（3/3）。",
                  "椰蛋树发动收获，炸蛋：蓄力升至3，摸一张牌。")
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual((engine.charges("P1", "zhadan"), self.hand_count(engine, "P1")), (3, 1))   # once a turn

    def test_a_taken_damage_fills_the_charge_the_same_way(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.play(engine, "skill:zhadan:AI1", Router({"zhadan:card": "sha"}))
        self.finish_turn(engine, Router())          # the draw of the next turn fills the hand
        mark = len(self.texts(engine))
        route = Router({"shouhuo:cost": FIRST})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual((engine.charges("P1", "zhadan"), self.hp(engine, "P1")), (3, 2))
        self.told(engine, mark, "椰蛋树发动收获，收获：获得1点蓄力（3/3）。",
                  "椰蛋树发动收获，炸蛋：蓄力升至3，摸一张牌。")

    def test_a_full_charge_or_an_empty_hand_is_left_alone(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        route = Router({"shouhuo:cost": FIRST})
        self.harm(engine, "P1", "AI1", 1, route)     # the charge is full and the hand empty: nothing
        self.assertEqual((engine.charges("P1", "zhadan"), self.hand_count(engine, "P1")), (3, 0))
        self.assertEqual(self.asked(route), [])
