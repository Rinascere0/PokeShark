"""The skills of 水晶灯火灵 (chandelure): 穿透."""

from __future__ import annotations

from tests.skill_case import PASS, SEATS, YES, Router, SkillCase, option

DUEL = ("chandelure", "caocao")
FIVE = ("chandelure", "guanyu", "zhangfei", "zhaoyun", "lvbu")


class ChuantouTests(SkillCase):
    def test_a_kill_that_hits_is_followed_by_a_deemed_kill_at_the_next_player(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"chuantou": YES})
        self.acted(engine, "play:kill", route)                       # at the first seat in reach
        self.assertEqual(self.asked(route), [("P1", "chuantou")])
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [3, 3, 3, 4, 4])
        self.assertEqual(engine.times_played_kill("P1"), 2)          # the deemed 杀 is a 杀 used
        self.told(engine, mark, "【杀】已锁定关羽为实际目标", "发动穿透，视为使用【杀】对张飞", "张飞受到水晶灯火灵造成的1点杀伤害",
                  "关羽受到水晶灯火灵造成的1点杀伤害")
        self.assertEqual(self.said(engine, "发动穿透"), 1)            # the deemed 杀 does not go on

    def test_the_next_player_may_dodge_the_deemed_kill(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI2", "shan")
        mark = len(self.texts(engine))
        route = Router({"chuantou": YES, "AI2:flash": lambda request: option(request, words="闪")})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "chuantou"), ("AI2", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2"), self.kinds(engine, "AI2")), (3, 4, []))
        self.told(engine, mark, "视为使用【杀】对张飞", "张飞打出或视为打出【闪】")

    def test_the_order_goes_round_past_the_hero(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        sha, = self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        # the target is the seat before the hero: the order goes round past it
        self.acted(engine, f"play:kill:{sha}:AI3", Router({"chuantou": YES}))
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [3, 3, 4, 3, 4])
        self.told(engine, mark, "视为使用【杀】对关羽")

    def test_nothing_follows_when_it_says_no_or_the_kill_was_dodged(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router({"chuantou": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "chuantou")])
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [3, 3, 4, 4, 4])
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "AI1", "shan")
        route = Router({"chuantou": YES, "AI1:flash": lambda request: option(request, words="闪")})
        self.acted(engine, "play:kill", route)                       # dodged: no hit, no follow-up
        self.assertEqual([kind for _, kind in self.asked(route)], ["flash"])
        self.assertEqual(self.said(engine, "发动穿透"), 0)

    def test_a_kill_only_played_in_a_duel_is_no_hit(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", "sha")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, category="kill"), "chuantou": YES})
        self.acted(engine, "play:duel", route)                       # its 杀 wins the 决斗: played, not used
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "duel_kill"], ["AI1", "P1"])
        self.assertNotIn("chuantou", [kind for _, kind in self.asked(route)])
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [3, 3, 4, 4, 4])
        self.told(engine, mark, "水晶灯火灵为决斗打出第1张【杀】", "关羽受到水晶灯火灵造成的1点决斗伤害")

    def test_with_nobody_after_the_target_the_prompt_comes_to_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"chuantou": YES})
        self.acted(engine, "play:kill", route)
        self.assertIn(("P1", "chuantou"), self.asked(route))
        self.assertEqual((self.hp(engine, "AI1"), self.said(engine, "发动穿透")), (3, 0))
        self.assertEqual(len(self.lines(engine, mark)), 3)
