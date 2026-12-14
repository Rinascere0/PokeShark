"""The skills of 姆克鹰 (staraptor): 舍身 and 豁命."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option


class SheshenTests(SkillCase):
    def test_a_kill_of_the_hero_deals_two_costs_one_vigour_and_draws_two(self) -> None:
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (2, 3))
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # the price pays two cards
        self.assertEqual(self.lines(engine, mark)[:4], [
            "姆克鹰使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到姆克鹰造成的2点杀伤害，体力降至2。",
            "姆克鹰发动舍身，以此法造成了伤害，失去1点体力并摸两张牌。"])

    def test_only_a_kill_that_deals_damage_costs_and_raises(self) -> None:
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.play(engine, "play:duel", Router({"duel_kill": PASS}))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (3, 4))    # a 决斗 is not raised
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "shan")
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪")}))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (4, 4))    # dodged: no damage, no loss
        self.assertEqual(self.said(engine, "舍身"), 0)

    def test_at_one_vigour_the_hero_dies_of_its_own_kill(self) -> None:
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        engine._player("P1").hp = 1
        mark = len(self.texts(engine))
        route = Router({"huoming": PASS})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertFalse(engine._player("P1").alive)
        self.assertEqual(self.asked(route), [("P1", "huoming")])           # dying all the same: 豁命 is offered
        self.told(engine, mark, "姆克鹰失去1点体力（当前0）。", "姆克鹰阵亡，身份公开。", "对局结束：对方胜利。")


class HuomingTests(SkillCase):
    def test_dying_it_deals_two_and_survives_where_the_target_dies(self) -> None:
        engine = self.scene(("staraptor", "caocao", "simayi", "guanyu", "lvbu"))
        self.clear_hand(engine)
        engine._player("AI3").hp = 2
        mark = len(self.texts(engine))
        route = Router({"huoming": YES, "huoming:target": "target:AI3"})
        self.harm(engine, "AI3", "P1", 4, route)
        self.assertEqual(self.hp(engine, "AI3"), 0)                         # two: 关羽 died of it
        self.assertTrue(engine._player("P1").alive)                         # and the hero stands again
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertTrue(engine.spent("P1", "huoming"))
        self.assertEqual(self.asked(route), [("P1", "huoming"), ("P1", "huoming:target")])
        self.told(engine, mark, "姆克鹰受到关羽造成的4点技能伤害，体力降至0。", "姆克鹰发动豁命，濒死时发动。",
                  "关羽受到姆克鹰造成的2点技能伤害，体力降至0。", "姆克鹰发动豁命，其因此死亡，回复至1点体力",
                  "姆克鹰的体力变为1。", "姆克鹰脱离濒死。")

    def test_the_other_living_the_hero_dies(self) -> None:
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        route = Router({"huoming": YES, "huoming:target": "target:AI1"})
        self.harm(engine, "AI1", "P1", 4, route)
        self.assertEqual(self.hp(engine, "AI1"), 2)                         # two, but 关羽 lives
        self.assertFalse(engine._player("P1").alive)
        self.assertTrue(engine.spent("P1", "huoming"))
        self.told(engine, mark, "关羽受到姆克鹰造成的2点技能伤害，体力降至2。", "姆克鹰阵亡，身份公开。", "对局结束：对方胜利。")

    def test_saying_no_it_dies_without_dealing_anything(self) -> None:
        engine = self.scene(("staraptor", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 4, Router({"huoming": PASS}))
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertFalse(engine._player("P1").alive)
        self.assertFalse(engine.spent("P1", "huoming"))
        self.assertEqual(self.lines(engine, mark), ["姆克鹰受到关羽造成的4点技能伤害，体力降至0。", "姆克鹰阵亡，身份公开。",
                                                    "对局结束：对方胜利。"])
