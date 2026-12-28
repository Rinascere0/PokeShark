"""The skills of 烈咬陆鲨 (garchomp): 蛇皮 and 逆鳞."""

from __future__ import annotations

from tests.skill_case import FIRST, LAST, Router, SkillCase, harm, option

DUEL = ("garchomp", "caocao")
THREE = ("garchomp", "caocao", "caocao")


def scales_on(engine, seat: str, times: int) -> None:
    """The seat gains ``times`` scales off the hero's 蛇皮, one a turn."""
    for _ in range(times):
        engine.state.turn_number += 1
        harm(engine, seat, "P1", 1, Router({"ask:shepi:pay": LAST}))


class ShepiTests(SkillCase):
    def test_a_damage_asks_its_source_for_a_scale_or_its_vigour(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"ask:shepi:pay": LAST})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [("AI1", "ask:shepi:pay")])
        self.assertEqual(self.lines(engine, mark), [
            "烈咬陆鲨受到曹操造成的1点技能伤害，体力降至3。",
            "烈咬陆鲨发动蛇皮，曹操获得一枚【鳞】（1/2）。",
        ])
        self.assertEqual((engine.flag("AI1", "lin"), engine.in_state("AI1", "lin")), (1, True))
        self.assertEqual(self.hp(engine, "AI1"), 4)               # the scale, not the vigour

    def test_the_cap_is_two_and_the_third_ask_takes_the_vigour_only(self) -> None:
        engine = self.scene(DUEL)
        scales_on(engine, "AI1", 2)
        self.assertEqual(engine.flag("AI1", "lin"), 2)
        engine.state.turn_number += 1
        mark = len(self.texts(engine))
        route = Router({"ask:shepi:pay": LAST})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.lines(engine, mark), [
            "烈咬陆鲨受到曹操造成的1点技能伤害，体力降至1。",
            "烈咬陆鲨发动蛇皮，曹操失去1点体力。",
            "曹操失去1点体力（当前3）。",
        ])
        self.assertEqual((engine.flag("AI1", "lin"), self.hp(engine, "AI1")), (2, 3))

    def test_it_is_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 1, Router({"ask:shepi:pay": LAST}))
        mark = len(self.texts(engine))
        route = Router({"ask:shepi:pay": LAST})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.lines(engine, mark), ["烈咬陆鲨受到曹操造成的1点技能伤害，体力降至2。"])
        self.assertEqual([r.kind for r in route.asked if "shepi" in r.kind], [])

    def test_scales_lower_the_hand_limit_by_one(self) -> None:
        engine = self.scene(DUEL)
        scales_on(engine, "AI1", 1)
        self.assertEqual((engine.modify("hand_limit", 4, player="AI1"),
                          engine.modify("hand_limit", 4, player="P1")), (3, 4))


class NilinTests(SkillCase):
    def test_it_strips_all_scales_discards_as_many_and_then_hurts_and_turns(self) -> None:
        engine = self.scene(DUEL)
        scales_on(engine, "AI1", 2)
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")
        crossbow = self.equip(engine, "AI1", "crossbow")[0]

        def crossbow_and_one(request):
            first = option(request, value=crossbow)
            other = next(item.choice_id for item in request.options
                         if item.category == "discard" and item.choice_id != first)
            return (first, other)

        mark = len(self.texts(engine))
        route = Router({"nilin:discard": crossbow_and_one, "nilin:what": "hurt"})
        self.play(engine, "skill:nilin:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "nilin:discard"), ("P1", "nilin:what")])
        self.assertEqual(self.lines(engine, mark), [
            "曹操发动逆鳞，移除曹操的2枚【鳞】。",
            "曹操弃置：【桃】、【诸葛连弩】。",
            "曹操受到烈咬陆鲨造成的1点技能伤害，体力降至3。",
            "烈咬陆鲨的武将牌翻面。",
        ])
        self.assertFalse(engine.flag("AI1", "lin"))
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.assertTrue(engine.is_turned_over("P1"))

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of 盖欧卡's 根源 of the same shape).  Another holder still holds scales: the offer
        would stand but for the limit."""
        engine = self.scene(THREE)
        scales_on(engine, "AI1", 1)
        scales_on(engine, "AI2", 1)
        self.clear_hand(engine, "AI1")
        route = Router({"nilin:what": "hurt"})
        self.play(engine, "skill:nilin:AI1", route)
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:nilin")])

    def test_the_more_option_strips_two_more_holders_and_neither_hurts_nor_turns(self) -> None:
        engine = self.scene(THREE)
        scales_on(engine, "AI1", 2)
        scales_on(engine, "AI2", 1)
        self.give(engine, "AI1", "tao")
        self.give(engine, "AI2", "tao")

        def want_min(request):
            return tuple(item.choice_id for item in request.options if item.category == "discard")[:request.min_choices]

        mark = len(self.texts(engine))
        route = Router({"nilin:discard": want_min, "nilin:what": "more", "nilin:more": FIRST})
        self.play(engine, "skill:nilin:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "nilin:discard"), ("P1", "nilin:what"),
                                             ("P1", "nilin:more"), ("P1", "nilin:discard")])
        self.told(engine, mark, "曹操发动逆鳞，移除曹操的2枚【鳞】。", "曹操弃置：",
                  "曹操发动逆鳞，移除曹操的1枚【鳞】。", "曹操弃置：")
        self.assertEqual((engine.flag("AI1", "lin"), engine.flag("AI2", "lin")), (None, None))
        self.assertEqual(self.hp(engine, "AI1"), 4)               # the hurt option did not run
        self.assertFalse(engine.is_turned_over("P1"))

    def test_beishui_loses_the_skill_and_does_both_options_in_order(self) -> None:
        engine = self.scene(THREE)
        scales_on(engine, "AI1", 2)
        scales_on(engine, "AI2", 1)
        self.clear_hand(engine, "AI1", "AI2")
        self.give(engine, "AI1", "sha", "frost_sword", "sha")   # the cards the discards name, in order
        self.give(engine, "AI2", "tao")

        def want_min(request):
            return tuple(item.choice_id for item in request.options if item.category == "discard")[:request.min_choices]

        mark = len(self.texts(engine))
        route = Router({"nilin:discard": want_min, "nilin:what": "both",
                        "ask:nilin:more": FIRST, "nilin:more": FIRST})
        self.play(engine, "skill:nilin:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "nilin:discard"), ("P1", "nilin:what"),
                                             ("P1", "ask:nilin:more"), ("P1", "ask:nilin:discard")])
        self.assertEqual(self.lines(engine, mark), [
            "曹操发动逆鳞，移除曹操的2枚【鳞】。",
            "曹操弃置：【杀】、【寒冰剑】。",
            "烈咬陆鲨失去【逆鳞】。",
            "烈咬陆鲨发动逆鳞，背水：失去【逆鳞】。",
            "曹操受到烈咬陆鲨造成的1点技能伤害，体力降至3。",
            "烈咬陆鲨的武将牌翻面。",
            "曹操发动逆鳞，移除曹操的1枚【鳞】。",
            "曹操弃置：【桃】。",
        ])   # the second holder discards the tao it was given
        self.assertNotIn("nilin", engine.skills_of("P1"))
        self.assertEqual((engine.flag("AI1", "lin"), engine.flag("AI2", "lin")), (None, None))
        self.assertTrue(engine.is_turned_over("P1"))
