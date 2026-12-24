"""The skills of 艾路雷朵 (gallade): 不屈, the limited end phase that buys an extra turn; 正义, which takes a trick's place."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase

FIVE = ("gallade", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""

TABLE = ("gallade", "caocao", "guanyu", "zhangfei", "zhaoyun")
"""The table of the scenes of 正义: 曹操 sits next to the hero, 关羽 beside him."""


class BufquTests(SkillCase):
    def test_an_end_phase_without_a_draw_draws_two_and_buys_an_extra_turn(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"buqu:what": "draw"})
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "buqu:what")])
        self.assertTrue(engine.spent("P1", "buqu"))
        self.assertEqual(self.hand_count(engine, "P1"), 4)      # the two of ① and the extra turn's draw phase
        self.told(engine, mark, "艾路雷朵摸2张牌。",
                  "艾路雷朵发动不屈，乘势：当前回合结束后，执行一个额外回合。",
                  "艾路雷朵的回合结束。", "艾路雷朵的回合开始。", "艾路雷朵摸了2张牌。")

    def test_the_other_branch_deals_one_damage(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"buqu:what": "hurt", "buqu:target": "target:AI1"})
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "buqu:what"), ("P1", "buqu:target")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hand_count(engine, "P1"), 2)      # the extra turn's draw phase alone
        self.assertTrue(engine.spent("P1", "buqu"))
        self.told(engine, mark, "关羽受到艾路雷朵造成的1点技能伤害，体力降至3。",
                  "艾路雷朵发动不屈，乘势：当前回合结束后，执行一个额外回合。")

    def test_a_decline_leaves_the_limited_unspent(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "buqu:what")])
        self.assertFalse(engine.spent("P1", "buqu"))

    def test_the_extra_turn_asks_nothing_at_its_own_end(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        route = Router({"buqu:what": "draw"})
        self.finish_turn(engine, route)
        self.assertTrue(engine.spent("P1", "buqu"))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [])


class ZhengyiTests(SkillCase):
    def test_it_takes_a_duel_s_place_and_answers_its_user(self) -> None:
        engine = self.scene(TABLE, seed=20261102)      # 20261220 until 2026-12-24: the pool grew, the deal moved
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI2")           # the deal of the deck 军争 gave AI2 a 无懈可击: it answered the duel
        self.give(engine, "AI1", "duel")
        self.top(engine, "shan")                                  # the card 代替 draws: no 杀 to answer the duel with
        self.it_is_the_turn_of(engine, "AI1")
        duel = next(item for item in self.action_ids(engine, "AI1") if "duel" in item and item.endswith(":AI2"))
        mark = len(self.texts(engine))
        route = Router({"zhengyi": YES})
        self.play(engine, duel, route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "zhengyi"), ("P1", "zhengyi")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 3, 4))
        self.assertEqual(self.hand_count(engine, "P1"), 1)      # the card 代替 drew
        self.assertEqual(engine.times_used("P1", "zhengyi:round", "round"), 1)
        self.told(engine, mark, "曹操使用【决斗】。", "艾路雷朵摸1张牌。",
                  "艾路雷朵发动正义，正义：代替关羽成为此牌的目标。",
                  "艾路雷朵未能打出【杀】，受到曹操造成的1点伤害。",
                  "艾路雷朵发动正义，视为使用【杀】对曹操。",
                  "曹操受到艾路雷朵造成的1点杀伤害，体力降至3。")

    def test_the_answer_after_the_settlement_may_be_declined(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        duel = next(item for item in self.action_ids(engine, "AI1") if "duel" in item and item.endswith(":AI2"))
        mark = len(self.texts(engine))
        route = Router({"zhengyi": lambda request: "yes" if "代替" in request.message else "pass"})
        self.play(engine, duel, route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "zhengyi"), ("P1", "zhengyi")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 4))
        self.told(engine, mark, "艾路雷朵发动正义，正义：代替关羽成为此牌的目标。")
        self.assertNotIn("视为使用【杀】对曹操", "。".join(self.lines(engine, mark)))

    def test_it_is_once_a_turn(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"zhengyi": YES})
        duel = next(item for item in self.action_ids(engine, "AI1") if "duel" in item and item.endswith(":AI2"))
        self.play(engine, duel, route, seat="AI1")
        self.assertEqual(engine.times_used("P1", "zhengyi:turn", "turn"), 1)
        duel = next(item for item in self.action_ids(engine, "AI1") if "duel" in item and item.endswith(":AI2"))
        self.play(engine, duel, route, seat="AI1")
        self.assertEqual(sum(1 for _seat, kind in self.asked(route) if kind == "zhengyi"), 2)   # the two of the first duel alone
        self.assertEqual(self.hp(engine, "AI2"), 3)             # the second duel ran unanswered at 关羽
        self.assertEqual(engine.times_used("P1", "zhengyi:round", "round"), 1)
