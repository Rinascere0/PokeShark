"""The skills of 拉帝欧斯 (latios): 流星 and 星群."""

from __future__ import annotations

from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.state import GamePhase

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

TABLE = ("latios", "guanyu", "lvbu", "machao", "zhaoyun")
"""The table of the scenes: 拉帝欧斯 with 关羽 and 马超 next to it, 吕布 and 赵云 across."""


class LiuxingTests(SkillCase):
    def test_a_sha_that_hurts_lets_the_hero_show_a_card_and_judge_and_lay_the_other_as_a_star(self) -> None:
        engine = self.scene(("latios", "guanyu"))
        self.clear_hand(engine)
        _, tao = self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        judged = self.top(engine, "negate", suit="spades")[0]
        mark = len(self.texts(engine))
        route = Router({"liuxing": YES, "liuxing:show": lambda request: option(request, value=tao),
                        "liuxing:keep": FIRST})                                 # the first offered: the card shown
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "liuxing"), ("P1", "liuxing:show"), ("P1", "liuxing:keep")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])                     # the card shown is kept
        self.assertEqual(self.pile(engine, "AI1", "star"), (judged,))
        self.told(engine, mark, "关羽受到拉帝欧斯造成的1点杀伤害，体力降至3。", "拉帝欧斯展示【桃】（hearts:3）。",
                  "拉帝欧斯进行流星判定，翻开【无懈可击】（spades:J）。",
                  "拉帝欧斯发动流星，将【无懈可击】（spades:J）置于关羽的武将牌上方，称为【星】。")

    def test_either_card_may_be_kept_and_nothing_is_laid_where_suit_or_sort_is_the_same(self) -> None:
        engine = self.scene(("latios", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        judged = self.top(engine, "negate", suit="spades")[0]
        route = Router({"liuxing": YES, "liuxing:keep": judged})                # the answer names the card to keep
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.kinds(engine, "P1"), ["negate"])                  # the judgement card, kept
        self.assertEqual(self.pile_kinds(engine, "AI1", "star"), ["tao"])       # the card shown, laid
        self.told(engine, 0, "拉帝欧斯展示【桃】（hearts:3）。", "拉帝欧斯进行流星判定，翻开【无懈可击】（spades:J）。",
                  "拉帝欧斯发动流星，将【桃】（hearts:3）置于关羽的武将牌上方，称为【星】。")
        engine = self.scene(("latios", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        judged = self.top(engine, "tao")[0]                  # a 桃 again: suit and sort both the same
        mark = len(self.texts(engine))
        route = Router({"liuxing": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "liuxing"), ("P1", "liuxing:show")])  # nothing to choose
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])                     # the card shown is back, nothing laid
        self.assertEqual(self.zone(engine, judged), "discard_pile")
        self.assertEqual(self.pile(engine, "AI1", "star"), ())
        self.told(engine, mark, "拉帝欧斯发动流星，两张牌的类别和花色都相同（【桃】（hearts:3）与【桃】（hearts:4））。")

    def test_each_star_brings_its_holder_a_step_nearer_and_nothing_is_asked_of_another_damage(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.assertEqual(engine.distance("P1", "AI2"), 2)
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI3"))
        self.drive(engine, engine.to_pile("AI2", "star", self.give(engine, "AI2", "tao")), Router())  # what 流星 leaves
        self.assertEqual(engine.distance("P1", "AI2"), 1)                       # the hero reckons the holder nearer ...
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI2", "AI3"))
        self.assertEqual(engine.distance("AI2", "P1"), 2)                       # ... the holder does not
        route = Router({"liuxing": YES})
        self.harm(engine, "P1", "AI1", 1, route)                                # not a 杀's damage
        self.assertEqual(self.asked(route), [])
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.acted(engine, "play:kill", route)                                  # no card in hand to show
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.said(engine, "发动流星"), 0)

    def test_a_card_of_the_same_sort_and_another_suit_differs_enough_now(self) -> None:
        engine = self.scene(("latios", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        judged = self.top(engine, "tao", suit="diamonds")[0]          # a 桃 again: the same sort, another suit
        mark = len(self.texts(engine))
        route = Router({"liuxing": YES, "liuxing:keep": FIRST})                 # the card shown is kept
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.pile(engine, "AI1", "star"), (judged,))           # the sort alone being the same is not enough
        self.told(engine, mark, "拉帝欧斯发动流星，将【桃】（diamonds:Q）置于关羽的武将牌上方，称为【星】。")

    def test_three_stars_are_all_a_holder_takes(self) -> None:
        engine = self.scene(("latios", "guanyu"))
        self.clear_hand(engine)
        stars = self.give(engine, "AI1", "tao", "tao", "tao")
        self.drive(engine, engine.to_pile("AI1", "star", stars), Router())
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        route = Router({"liuxing": YES, "liuxing:show": FIRST})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [])                              # at three the hero is not asked again
        self.assertEqual(len(self.pile(engine, "AI1", "star")), 3)


class XingqunTests(SkillCase):
    def stars(self) -> GameEngine:
        """A scene where 关羽 holds two 星 and 吕布 one (laid by hand: what 流星 leaves)."""
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.drive(engine, engine.to_pile("AI1", "star", self.give(engine, "AI1", "tao", "tao")), Router())
        self.drive(engine, engine.to_pile("AI2", "star", self.give(engine, "AI2", "tao")), Router())
        return engine

    def test_every_star_hurts_its_holder_the_hero_loses_a_point_of_most_vigour_its_turn_and_its_next_turn(self) -> None:
        engine = self.stars()
        mark = len(self.texts(engine))
        route = Router({"xingqun": YES}, default=PASS)
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xingqun")])
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (2, 3))
        self.assertEqual(self.pile(engine, "AI1", "star") + self.pile(engine, "AI2", "star"), ())
        self.told(engine, mark, "拉帝欧斯发动星群，减1点体力上限，弃置场上全部【星】。", "拉帝欧斯减1点体力上限（当前3/3）。",
                  "拉帝欧斯发动星群，弃置关羽的2张【星】。", "关羽受到拉帝欧斯造成的2点技能伤害，体力降至2。",
                  "拉帝欧斯发动星群，弃置吕布的1张【星】。", "吕布受到拉帝欧斯造成的1点技能伤害，体力降至3。",
                  "拉帝欧斯的回合立即结束。", "拉帝欧斯的回合结束。")
        self.assertFalse(engine.is_turned_over("P1"))                     # no flip any more
        self.told(engine, mark, "关羽的回合开始。", "马超的回合结束。", "拉帝欧斯的回合开始。", "拉帝欧斯摸了2张牌。")
        self.assertEqual((engine.state.current_player_id, engine.state.phase), ("P1", GamePhase.PLAY))
        self.assertTrue(engine.spent("P1", "xingqun"))
        self.drive(engine, engine.to_pile("AI1", "star", self.give(engine, "AI1", "tao")), Router())
        route = Router({"xingqun": YES})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                                 # once a game

    def test_saying_no_changes_nothing_and_nothing_is_asked_without_a_star(self) -> None:
        engine = self.scene(TABLE)
        route = Router({"xingqun": YES})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        engine = self.stars()
        route = Router({"xingqun": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xingqun")])
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (4, 4))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (4, 4))
        self.assertEqual(len(self.pile(engine, "AI1", "star")), 2)
        self.assertEqual(len(self.pile(engine, "AI2", "star")), 1)
        self.assertFalse(engine.is_turned_over("P1"))
        self.assertFalse(engine.spent("P1", "xingqun"))
        self.assertEqual(self.said(engine, "星群"), 0)
