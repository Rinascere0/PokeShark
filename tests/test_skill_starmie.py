"""The skills of 宝石海星 (starmie): 迅星 and 发光."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

DUEL = ("starmie", "caocao")


class XunxingTests(SkillCase):
    def test_a_kill_that_is_the_first_card_of_the_phase_cannot_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": FIRST})                     # would play the 闪
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("AI1", "flash"), self.asked(route))
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["shan"]))
        self.assertEqual(engine.times_used("P1", "xunxing:cards", "play"), 1)
        self.told(engine, mark, "宝石海星使用【杀】", "曹操受到宝石海星造成的1点杀伤害")

    def test_a_kill_after_another_card_can_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "sha")
        self.give(engine, "AI1", "shan")
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.acted(engine, "equip:", route)
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1", equipment=True)), (4, ["crossbow"]))

    def test_with_a_crossbow_only_the_first_kill_cannot_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.acted(engine, "play:kill", route)
        self.acted(engine, "play:kill", route)
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], ["AI1"])    # the second only
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))
        self.told(engine, mark, "曹操受到宝石海星造成的1点杀伤害", "曹操打出或视为打出【闪】")
        self.assertEqual(self.said(engine, "宝石海星使用【杀】"), 2)
        self.assertEqual(self.said(engine, "曹操受到宝石海星造成的1点杀伤害"), 1)

    def test_a_kill_it_uses_in_another_players_turn_can_be_dodged(self) -> None:
        engine = self.scene(("caocao", "starmie", "guanyu", "zhangfei", "lvbu"))
        self.clear_hand(engine)
        borrow = self.give(engine, "P1", "borrow_sword")[0]
        self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "sha")
        self.give(engine, "AI2", "shan")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, category="kill"),
                        "AI2:flash": lambda request: option(request, words="闪")})
        # the card names both its seats when it is used: the wielder, then whom its 杀 is aimed at (2026-12-11)
        self.acted(engine, f"play:borrow_sword:{borrow}:AI1:AI2", route)
        self.assertEqual(self.asked(route), [("AI1", "duel_kill"), ("AI2", "flash")])
        self.assertEqual((self.hp(engine, "AI2"), self.kinds(engine, "AI1")), (4, []))
        self.told(engine, mark, "宝石海星以借刀杀人的效果对关羽使用【杀】", "关羽打出或视为打出【闪】")



def the_others(request):
    """Every seat named, none of the pass: whom 发光's hero calls on."""
    return tuple(o.choice_id for o in request.options if o.choice_id != "pass")

class FaguangTests(SkillCase):
    def test_the_hand_is_shown_and_a_player_in_range_may_let_the_hero_draw(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "draw"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan", "sha"])
        self.assertEqual(self.lines(engine, mark), ["宝石海星展示所有手牌：【桃】（hearts:3）、【闪】（hearts:2）。", "宝石海星摸1张牌。"])

    def test_a_player_in_range_may_use_a_kill_at_the_hero(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "sha"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:sha"), ("P1", "flash")])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "AI1")), (2, []))
        self.told(engine, mark, "展示所有手牌", "曹操使用【杀】", "宝石海星受到曹操造成的1点杀伤害")

    def test_a_player_in_range_may_take_a_hand_card_and_deem_a_kill_at_the_hero(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "take",
                        "ask:faguang:take": lambda request: option(request, words="桃")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:take"), ("P1", "flash")])
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["shan"], ["tao"]))
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "曹操视为使用【杀】对宝石海星", "宝石海星受到曹操造成的1点杀伤害")

    def test_nothing_happens_when_it_says_no_or_has_no_hand(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"faguang": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang")])
        self.assertEqual(self.lines(engine, mark), [])
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        route = Router({"faguang": YES})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])

    def test_only_the_players_in_attack_range_choose(self) -> None:
        engine = self.scene(("starmie", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.give(engine, "AI3", "tao")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others,
                        "ask:faguang:choose": lambda request: "draw" if request.player_id == "AI1" else "take",
                        "ask:faguang:take": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "ask:faguang:choose"], ["AI1", "AI3"])
        self.assertEqual([o.choice_id for r in route.asked if r.kind == "faguang:who" for o in r.options if o.choice_id != "pass"],
                         ["target:AI1", "target:AI3"])                      # whom the range reaches, in turn order
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI3")), (["shan", "draw_two"], ["tao", "tao"]))
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "宝石海星摸1张牌", "赵云视为使用【杀】对宝石海星")
