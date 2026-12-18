"""The skills of 纸御剑 (kartana): 纸御, which feeds on the 杀 and thickens the rest; 剑刃, the paid kill whose targets answer."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, option

DUEL = ("kartana", "caocao")
"""The duel: 曹操 across the hero, so a 杀 of the hand can be driven at it."""

FIVE = ("kartana", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 and 赵云 within reach of the hero's 杀."""


class PaperTests(SkillCase):
    def test_a_sha_s_damage_draws_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        self.drive(engine, engine.use_as("AI1", "sha", (), ("P1",)), Router())
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (2, 1))
        self.told(engine, mark, "纸御剑受到曹操造成的1点杀伤害，体力降至2。", "纸御剑摸1张牌。")

    def test_a_skill_s_damage_is_one_heavier_and_draws_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (1, 0))
        self.told(engine, mark, "纸御剑发动纸御，纸御：此伤害+1。", "纸御剑受到曹操造成的2点技能伤害，体力降至1。")


class JianrenTests(SkillCase):
    def test_the_paid_boost(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren": YES, "jianren:cost": lambda request: option(request, words="桃"),
                        "jianren:what": "boost", "jianren:target": "target:AI1"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        # only ①: no 背水 question and no answer of the target's -- it needs both branches (2026-12-18)
        self.assertEqual(self.asked(route), [("P1", "jianren"), ("P1", "jianren:cost"), ("P1", "jianren:what"),
                                             ("P1", "jianren:target")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.kinds(engine, "P1")), (2, 3, []))
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀对关羽伤害+1。",
                   "关羽受到纸御剑造成的2点杀伤害，体力降至2。")

    def test_the_uncounted_kill_alone_stays_without_the_backwater(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren": YES, "jianren:cost": lambda request: option(request, words="桃"),
                        "jianren:what": "uncounted"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "jianren"), ("P1", "jianren:cost"), ("P1", "jianren:what")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (3, 3))
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀不计次数。",
                  "关羽受到纸御剑造成的1点杀伤害，体力降至3。")

    def test_the_two_branches_at_once(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren": YES, "jianren:cost": lambda request: option(request, words="桃"),
                        "jianren:what": "both", "jianren:target": "target:AI1"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        # both: the 背水 question follows (answered yes here), and the target is asked (declined: no key of its own)
        self.assertEqual(self.asked(route), [("P1", "jianren"), ("P1", "jianren:cost"), ("P1", "jianren:what"),
                                             ("P1", "jianren:target"), ("P1", "jianren"), ("AI1", "ask:jianren")])
        self.assertEqual((self.hp(engine, "AI1"), engine.times_played_kill("P1")), (2, 0))
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀对关羽伤害+1。",
                  "纸御剑发动剑刃，剑刃：此杀不计次数。")

    def test_without_another_card_nothing_is_declared(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        route = Router()
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_an_uncounted_kill_frees_one_more(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "sha", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren": lambda request: "yes" if "弃置一张其他牌" in request.message else "pass",
                        "jianren:what": "uncounted", "jianren:cost": lambda request: option(request, words="桃")})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "jianren"), ("P1", "jianren:cost"), ("P1", "jianren:what")])
        self.assertEqual((engine.times_played_kill("P1"), self.kinds(engine, "P1")), (0, ["sha", "tao"]))
        self.told(engine, mark, "纸御剑发动剑刃，剑刃：此杀不计次数。")
        route = Router()
        self.play(engine, self.kill_at(engine, "AI3"), route)
        self.assertEqual(engine.times_played_kill("P1"), 1)
        self.assertEqual(self.hp(engine, "AI3"), 3)
        self.assertEqual([item for item in self.action_ids(engine) if "kill" in item], [])   # the turn's kills are spent

    def test_the_targets_may_answer_by_the_backwater(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren": YES, "jianren:cost": lambda request: option(request, words="桃"),
                        "jianren:what": "both", "jianren:target": "target:AI1", "AI1:ask:jianren": YES})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", "jianren"), ("P1", "jianren:cost"), ("P1", "jianren:what"),
                                             ("P1", "jianren:target"), ("P1", "jianren"), ("AI1", "ask:jianren")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 2))
        self.told(engine, mark, "关羽发动剑刃，视为使用【杀】对纸御剑。",
                  "纸御剑受到关羽造成的1点杀伤害，体力降至2。", "纸御剑摸1张牌。")

    def kill_at(self, engine, seat_target):
        return next(item for item in self.action_ids(engine) if "kill" in item and item.endswith(":" + seat_target))
