"""The skills of 比克提尼 (victini): 热焰 pays a fresh price each game for its fire; 胜星 turns the prices paid into draws."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase, option

FIVE = ("victini", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽, 张飞 and 赵云 are the fire's targets."""


class ReyanTests(SkillCase):
    def test_a_price_fresh_each_game_and_the_fire(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"reyan:price": FIRST, "reyan:cost": lambda request: option(request, words="桃")})
        self.play(engine, "skill:reyan:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "reyan:price"), ("P1", "reyan:cost")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, []))
        self.assertEqual(engine.flag("P1", "reyan_taken"), ("discard",))
        self.told(engine, mark, "比克提尼发动热焰，弃置【桃】。", "比克提尼发动热焰，热焰：对关羽造成1点火焰伤害。",
                   "关羽受到比克提尼造成的1点火属性技能伤害，体力降至3。")
        self.assertEqual([item for item in self.action_ids(engine) if "reyan" in item], [])   # once a play phase
        self.assertIn("skill:shengxing", self.action_ids(engine))

    def test_the_next_prices_are_vigour_then_the_turn(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")
        self.play(engine, "skill:reyan:AI1", Router({"reyan:price": FIRST,
                                                     "reyan:cost": lambda request: option(request, words="桃")}))
        self.finish_turn(engine, Router())
        route = Router({"reyan:price": "vigour"})
        self.play(engine, "skill:reyan:AI2", route)
        self.assertEqual(self.asked(route), [("P1", "reyan:price")])     # the target comes with the action
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI2")), (3, 3))
        self.assertEqual(engine.flag("P1", "reyan_taken"), ("discard", "vigour"))
        self.finish_turn(engine, Router())
        route = Router({"reyan:price": "turn"})
        self.play(engine, "skill:reyan:AI3", route)
        self.assertEqual(self.asked(route), [("P1", "reyan:price")])
        self.assertEqual((engine.flag("P1", "reyan_taken"), engine.is_turned_over("P1")),
                         (("discard", "vigour", "turn"), True))
        self.told(engine, len(self.texts(engine)) - 3, "比克提尼的武将牌翻面。")

    def test_a_fire_kill_draws_two(self) -> None:
        engine = self.scene(FIVE, seed=20261110)      # 20261216 until 2026-12-24: the pool grew, the deal moved
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI2")
        self.clear_hand(engine, "AI3")
        self.clear_hand(engine, "AI4")
        self.give(engine, "AI2", "tao")                           # the one rescuer, with its 桃
        self.harm(engine, "P1", "AI1", 3, Router())
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"reyan:price": "discard", "reyan:cost": FIRST})
        self.play(engine, "skill:reyan:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "reyan:price"), ("P1", "reyan:cost"), ("AI2", "rescue")])
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "P1"), engine.finished), (0, 2, False))
        self.told(engine, mark, "关羽阵亡，身份公开。", "比克提尼摸2张牌。")


class ShengxingTests(SkillCase):
    def test_it_is_not_offered_before_a_price_was_paid(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.assertEqual([item for item in self.action_ids(engine) if "shengxing" in item], [])
        self.give(engine, "P1", "tao")
        self.play(engine, "skill:reyan:AI1", Router({"reyan:price": FIRST,
                                                     "reyan:cost": lambda request: option(request, words="桃")}))
        self.assertIn("skill:shengxing", self.action_ids(engine))

    def test_the_prices_paid_become_draws(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")
        self.play(engine, "skill:reyan:AI1", Router({"reyan:price": FIRST,
                                                     "reyan:cost": lambda request: option(request, words="桃")}))
        mark = len(self.texts(engine))
        route = Router({"shengxing:pay": "max", "shengxing:target": "target:P1"})
        self.play(engine, "skill:shengxing", route)
        self.assertEqual(self.asked(route), [("P1", "shengxing:pay"), ("P1", "shengxing:target")])
        self.assertEqual((engine.max_hp_of("P1"), self.hp(engine, "P1"), self.hand_count(engine, "P1")), (3, 3, 1))
        self.told(engine, mark, "比克提尼减1点体力上限（当前3/3）。", "比克提尼摸1张牌。")

    def test_two_prices_draw_for_two_seats(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")
        self.play(engine, "skill:reyan:AI1", Router({"reyan:price": FIRST,
                                                     "reyan:cost": lambda request: option(request, words="桃")}))
        self.finish_turn(engine, Router())
        self.play(engine, "skill:reyan:AI2", Router({"reyan:price": "vigour"}))
        mark = len(self.texts(engine))
        route = Router({"shengxing:pay": "max", "shengxing:target": ("target:P1", "target:AI2")})
        self.play(engine, "skill:shengxing", route)
        self.assertEqual(self.asked(route), [("P1", "shengxing:pay"), ("P1", "shengxing:target")])
        self.told(engine, mark, "比克提尼减1点体力上限（当前3/3）。", "比克提尼摸1张牌。", "张飞摸1张牌。")
