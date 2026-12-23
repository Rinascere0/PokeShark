"""The skills of 迅捷虫 (accelgor): 专爱."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

DUEL = ("accelgor", "caocao")


class ZhuanaiTests(SkillCase):
    def test_the_first_card_of_the_phase_is_covered_and_no_seat_answers_it_in_any_form(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES, "flash": lambda request: option(request, words="闪")})
        self.fired(engine, "play_started", "P1", route)              # the entry is the play phase's start
        self.assertEqual(self.asked(route), [("P1", "zhuanai")])
        self.acted(engine, "play:kill", route)                       # the first card: of its own category
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], [])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.acted(engine, "play:kill", route)                       # the second of its category: covered
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], [])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (2, ["shan", "shan", "shan"]))
        self.assertEqual(self.said(engine, "仅有一个目标，不可被响应"), 2)
        self.told(engine, mark, "迅捷虫发动专爱，进入专爱状态", "此牌是本阶段首张牌且仅有一个目标，不可被响应",
                  "曹操受到迅捷虫造成的1点杀伤害", "此牌与第一张牌类型相同且仅有一个目标，不可被响应")

    def test_a_covered_kill_is_not_put_to_the_judgement_of_the_bagua_formation(self) -> None:
        # the user's word of 2026-12-22: 不可被响应即不能以任何形式被闪，八卦阵开不了
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.equip(engine, "AI1", "bagua_formation")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES, "flash": lambda request: option(request, words="闪")})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)                       # the first card: covered
        self.acted(engine, "play:kill", route)                       # the second of its category: covered
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], [])
        self.assertEqual([text for text in self.texts(engine)[mark:] if "八卦阵" in text], [])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.told(engine, mark, "此牌是本阶段首张牌且仅有一个目标，不可被响应", "曹操受到迅捷虫造成的1点杀伤害")

    def test_only_the_first_two_of_the_category_are_covered(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan", "shan", "shan")
        route = Router({"zhuanai": YES, "flash": lambda request: option(request, words="闪")})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)                       # the first card: covered
        self.acted(engine, "play:kill", route)                       # the second of its category: covered
        self.acted(engine, "play:kill", route)                       # the third: answered as any 杀
        self.acted(engine, "play:kill", route)                       # the fourth: answered as any 杀
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"],
                         ["AI1", "AI1"])                               # the third and the fourth 杀 alone
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (2, ["shan", "shan"]))
        self.assertEqual(self.said(engine, "仅有一个目标，不可被响应"), 2)

    def test_a_card_of_another_sort_costs_a_hand_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "draw_two", "tao")
        self.clear_hand(engine, "AI1")
        self.top(engine, "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES, "zhuanai:owe": lambda request: option(request, words="桃")})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)                       # basic: the first card, covered
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], [])
        self.acted(engine, "play:draw_two", route)                   # a trick: another sort
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "zhuanai:owe"], ["zhuanai:owe"])
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "AI1")), (["sha", "tao"], 3))
        self.told(engine, mark, "迅捷虫使用【无中生有】", "迅捷虫发动专爱，弃置【桃】")

    def test_the_cost_is_a_hand_card_and_the_equipment_is_left(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "axe")
        self.give(engine, "P1", "sha", "draw_two")
        self.clear_hand(engine, "AI1")
        self.top(engine, "tao")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES, "zhuanai:owe": FIRST})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)
        self.acted(engine, "play:draw_two", route)
        self.assertIn("axe", self.kinds(engine, "P1", equipment=True))        # the cost came from the hand alone
        self.told(engine, mark, "迅捷虫发动专爱，弃置【桃】。")

    def test_a_counter_kill_of_the_first_card_s_sort_neither_costs_nor_is_answered(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "duel", "tao", "tao")
        self.give(engine, "AI1", "sha", "sha")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES, "duel_kill": lambda request: option(request, category="kill"),
                        "zhuanai:owe": lambda request: option(request, words="桃")})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)                       # the first card: basic, covered
        self.acted(engine, "play:duel", route)                       # a trick: another sort, the cost is owed
        # the 杀 of the duel is of the first card's category: it costs nothing, and 曹操 may not answer it
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "P1"), self.hp(engine, "AI1")),
                         (["tao"], 4, 2))
        self.told(engine, mark, "曹操为决斗打出第1张【杀】",
                  "迅捷虫为决斗打出第1张【杀】", "曹操不可响应此牌，未能打出【杀】",
                  "曹操受到迅捷虫造成的1点决斗伤害", "迅捷虫发动专爱，弃置【桃】")

    def test_a_trick_of_the_sort_of_the_first_card_cannot_be_nullified_nor_answered(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "draw_two", "duel", "tao")
        self.give(engine, "AI1", "sha", "negate")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": YES})
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:draw_two", route)                   # a trick: the first card, covered
        self.acted(engine, "play:duel", route)                       # of the same sort: covered too
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "nullification"], [])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["sha", "negate"]))
        self.told(engine, mark, "迅捷虫使用【无中生有】", "此牌是本阶段首张牌且仅有一个目标，不可被响应",
                  "【无中生有】不可被【无懈可击】响应", "迅捷虫使用【决斗】",
                  "此牌与第一张牌类型相同且仅有一个目标，不可被响应", "【决斗】不可被【无懈可击】响应",
                  "曹操不可响应此牌，未能打出【杀】", "曹操受到迅捷虫造成的1点决斗伤害")

    def test_saying_no_leaves_the_phase_free_and_the_first_card_counts_all_the_same(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "draw_two", "tao")
        self.clear_hand(engine, "AI1")
        route = Router({"zhuanai": PASS})
        self.fired(engine, "play_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "zhuanai")])
        route = Router()
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.said(engine, "专爱"), 0)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "sha", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhuanai": PASS, "zhuanai:owe": lambda request: option(request, words="桃")})
        self.acted(engine, "equip:", route)                          # an equipment card: the first of the phase
        self.fired(engine, "play_started", "P1", route)
        self.acted(engine, "play:kill", route)                       # a basic card: of another sort
        # declined: nothing owed, though the equipment was the phase's first card
        self.assertNotIn(("P1", "zhuanai:owe"), self.asked(route))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "P1", equipment=True)),
                         (["tao"], ["tao", "crossbow"]))
        self.told(engine, mark, "迅捷虫装备【诸葛连弩】")
