"""The skills of 迅捷虫 (accelgor): 专爱."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase, option

DUEL = ("accelgor", "caocao")


class ZhuanaiTests(SkillCase):
    def test_a_card_of_the_sort_of_the_first_card_of_the_phase_cannot_be_answered(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.acted(engine, "skill:zhuanai", route)
        self.acted(engine, "play:kill", route)                       # the first card: as any 杀
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], ["AI1"])
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.acted(engine, "play:kill", route)                       # a basic card again
        # no second 闪 was asked for
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], ["AI1"])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["shan"]))
        self.assertEqual(self.said(engine, "此牌与第一张牌类型相同，不可被响应"), 1)
        self.told(engine, mark, "迅捷虫发动专爱，本阶段使用或打出的牌", "此牌与第一张牌类型相同，不可被响应", "曹操受到迅捷虫造成的1点杀伤害")

    def test_a_card_of_another_sort_costs_another_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "draw_two", "tao")
        self.clear_hand(engine, "AI1")
        self.top(engine, "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"zhuanai:owe": lambda request: option(request, words="桃")})
        self.acted(engine, "skill:zhuanai", route)
        self.acted(engine, "play:kill", route)                       # basic: the first card
        self.assertNotIn(("P1", "zhuanai:owe"), self.asked(route))
        self.acted(engine, "play:draw_two", route)                   # a trick: another sort
        self.assertEqual(self.asked(route), [("AI1", "jianxiong"), ("P1", "zhuanai:owe")])
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "AI1")), (["sha", "tao"], 3))
        self.told(engine, mark, "迅捷虫使用【无中生有】", "迅捷虫发动专爱，弃置【桃】")

    def test_a_card_played_for_another_one_costs_another_card_the_same(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", "sha", "tao", "tao")
        self.give(engine, "AI1", "sha", "sha")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, category="kill"),
                        "zhuanai:owe": lambda request: option(request, words="桃")})
        self.acted(engine, "skill:zhuanai", route)
        self.acted(engine, "play:duel", route)                       # the first card: a trick
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "zhuanai:owe"], ["zhuanai:owe"])
        # its 杀 of the duel cost a 桃
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "P1")), (["tao"], 3))
        self.told(engine, mark, "曹操为决斗打出第1张【杀】", "迅捷虫发动专爱，弃置【桃】", "迅捷虫为决斗打出第1张【杀】")

    def test_a_trick_of_the_sort_of_the_first_card_cannot_be_nullified_nor_answered(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "draw_two", "duel", "tao")
        self.give(engine, "AI1", "sha", "negate")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:zhuanai", route)
        self.acted(engine, "play:draw_two", route)                   # a trick: the first card
        self.acted(engine, "play:duel", route)                       # asked of AI1 for the first card only
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "nullification"], ["AI1"])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["sha", "negate"]))
        self.told(engine, mark, "迅捷虫使用【决斗】", "此牌与第一张牌类型相同，不可被响应", "【决斗】不可被【无懈可击】响应",
                  "曹操不可响应此牌，未能打出【杀】", "曹操受到迅捷虫造成的1点决斗伤害")

    def test_the_first_card_counts_whether_it_came_before_the_button_and_the_skill_is_once_a_phase(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "sha", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhuanai:owe": lambda request: option(request, words="桃")})
        self.acted(engine, "equip:", route)                          # an equipment card: the first of the phase
        self.acted(engine, "skill:zhuanai", route)
        self.acted(engine, "play:kill", route)                       # a basic card: of another sort
        self.assertIn(("P1", "zhuanai:owe"), self.asked(route))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "P1", equipment=True)), ([], ["crossbow"]))
        self.assertNotIn("skill:zhuanai", self.action_ids(engine))
        self.assertEqual(engine.times_used("P1", "zhuanai", "play"), 1)
        self.told(engine, mark, "迅捷虫装备【诸葛连弩】", "迅捷虫发动专爱，本阶段", "迅捷虫发动专爱，弃置【桃】")
