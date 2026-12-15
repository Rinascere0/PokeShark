"""The skills of 快龙 (dragonite): 神速 strikes at each round's opening and re-arms 多鳞; 多鳞 softens or stops one blow."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase, option

FIVE = ("dragonite", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 and 张飞 are the strike's targets."""


class ShensuTests(SkillCase):
    def test_the_strike_at_the_round_s_start(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"shensu": "yes", "shensu:cost": lambda request: option(request, words="桃"),
                        "shensu:target": "target:AI1"})
        self.fired(engine, "round_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "shensu"), ("P1", "shensu:cost"), ("P1", "shensu:target")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, []))
        self.assertFalse(engine.spent("P1", "duolin"))
        self.told(engine, mark, "快龙发动神速，弃置【桃】。", "快龙发动神速，视为使用【杀】对关羽。",
                   "关羽受到快龙造成的1点杀伤害，体力降至3。")

    def test_a_hit_resets_a_spent_duolin(self) -> None:
        engine = self.scene(FIVE)
        self.harm(engine, "AI1", "P1", 1, Router({"duolin": "yes"}))    # unhurt, 多鳞 prevents and is spent
        self.assertEqual((self.hp(engine, "P1"), engine.spent("P1", "duolin")), (4, True))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.clear_hand(engine, "AI2")
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"shensu": "yes", "shensu:cost": FIRST, "shensu:target": "target:AI2"})
        self.fired(engine, "round_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "shensu"), ("P1", "shensu:cost"), ("P1", "shensu:target")])
        self.assertEqual((self.hp(engine, "AI2"), engine.spent("P1", "duolin")), (3, False))
        self.told(engine, mark, "快龙重置多鳞。", "快龙发动神速，神速：此杀造成过伤害，重置多鳞。")

    def test_a_dodged_strike_resets_nothing(self) -> None:
        engine = self.scene(FIVE)
        self.harm(engine, "AI1", "P1", 1, Router({"duolin": "yes"}))    # 多鳞 is spent
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"shensu": "yes", "shensu:cost": lambda request: option(request, words="桃"),
                        "shensu:target": "target:AI1", "AI1:flash": FIRST})
        self.fired(engine, "round_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "shensu"), ("P1", "shensu:cost"), ("P1", "shensu:target"),
                                             ("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), engine.spent("P1", "duolin")), (4, True))
        self.told(engine, mark, "关羽打出或视为打出【闪】。")


class DuolinTests(SkillCase):
    def test_unhurt_it_prevents_the_blow(self) -> None:
        engine = self.scene(FIVE)
        mark = len(self.texts(engine))
        route = Router({"duolin": "yes"})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "duolin")])
        self.assertEqual((self.hp(engine, "P1"), engine.spent("P1", "duolin")), (4, True))
        self.told(engine, mark, "快龙发动多鳞，多鳞：未受伤，防止此次伤害。")

    def test_hurt_it_softens_by_one(self) -> None:
        engine = self.scene(FIVE)
        self.harm(engine, "AI1", "P1", 1, Router({"duolin": "yes"}))    # the prevent spends it
        self.harm(engine, "AI1", "P1", 1, Router())                     # the hero is hurt now, at 3 of 4
        self.clear_hand(engine, "AI2")
        self.give(engine, "P1", "sha")
        route = Router({"shensu": "yes", "shensu:cost": FIRST, "shensu:target": "target:AI2"})
        self.fired(engine, "round_started", "P1", route)                # the hit resets 多鳞
        self.assertFalse(engine.spent("P1", "duolin"))
        mark = len(self.texts(engine))
        route = Router({"duolin": "yes"})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "duolin")])
        self.assertEqual((self.hp(engine, "P1"), engine.spent("P1", "duolin")), (3, True))
        self.told(engine, mark, "快龙发动多鳞，多鳞：此伤害-1。", "对快龙的伤害被抵消。")
