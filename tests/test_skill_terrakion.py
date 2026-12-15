"""The skills of 代拉基翁 (terrakion): 近战 and 英勇, the near duels its 杀 become."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase, option

FIVE = ("terrakion", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""


class JinzhanTests(SkillCase):
    def test_every_seat_is_one_nearer_to_the_hero_and_to_nobody_else(self) -> None:
        engine = self.scene(FIVE)
        self.assertEqual([engine.distance("P1", seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [1, 1, 1, 1])
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI2", "AI4", "AI3"))      # the seats across too, with a reach of one
        self.assertEqual((engine.distance("AI2", "P1"), engine.distance("AI1", "P1")), (2, 1))
        plain = self.scene(("caocao", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        self.assertEqual([plain.distance("P1", seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [1, 2, 1, 2])
        self.assertEqual(plain.kill_targets("P1"), ("AI1", "AI3"))

    def test_a_seat_a_horse_keeps_at_two_is_out_of_reach(self) -> None:
        engine = self.scene(FIVE)
        self.equip(engine, "AI2", "dilu")
        self.assertEqual(engine.distance("P1", "AI2"), 2)
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI4", "AI3"))


class YingyongTests(SkillCase):
    def test_a_kill_of_the_hand_is_used_as_a_duel_at_a_neighbour(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"yingyong:card": lambda request: option(request, words="杀")})
        self.play(engine, "skill:yingyong:AI1", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(engine.times_played_kill("P1"), 0)                # a 决斗 was used, not a 杀
        self.assertEqual(self.asked(route), [("P1", "yingyong:card")])
        self.told(engine, mark, "代拉基翁发动英勇，使用【决斗】。", "关羽未能打出【杀】，受到代拉基翁造成的1点伤害。",
                   "关羽受到代拉基翁造成的1点决斗伤害，体力降至3。")

    def test_it_is_once_a_turn_for_each_target(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.play(engine, "skill:yingyong:AI1", Router({"yingyong:card": FIRST}))
        offered = sorted(item.split(":")[2] for item in self.action_ids(engine) if item.startswith("skill:yingyong:"))
        self.assertEqual(offered, ["AI2", "AI3", "AI4"])
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.finish_turn(engine, Router())
        self.assertEqual(engine.state.turn_number, 8)                       # the four other seats' turns went by
        self.assertIn("skill:yingyong:AI1", self.action_ids(engine))

    def test_only_at_distance_one_and_only_with_a_kill_in_hand(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.equip(engine, "AI2", "dilu")
        self.give(engine, "P1", "sha")
        self.assertEqual(engine.distance("P1", "AI2"), 2)
        self.assertNotIn("skill:yingyong:AI2", self.action_ids(engine))
        self.assertIn("skill:yingyong:AI1", self.action_ids(engine))
        engine = self.scene(("terrakion", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.assertEqual(self.action_ids(engine), [])

    def test_two_duels_a_turn_at_the_most(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "sha")
        route = Router({"yingyong:card": FIRST})
        self.play(engine, "skill:yingyong:AI1", route)
        offered = sorted(item.split(":")[2] for item in self.action_ids(engine) if item.startswith("skill:yingyong:"))
        self.assertEqual(offered, ["AI2", "AI3", "AI4"])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 4))
        self.play(engine, "skill:yingyong:AI2", route)
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:yingyong:")], [])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 3))
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])       # the duels took no card of the hand
        self.assertEqual(self.asked(route), [("P1", "yingyong:card"), ("P1", "yingyong:card")])
