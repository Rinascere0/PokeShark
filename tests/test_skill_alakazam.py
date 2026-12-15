"""The skills of 胡地 (alakazam): 魔守, which gates the damage it receives, and 强念, which reads a 杀's target."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import Router, SkillCase, option

DUEL = ("alakazam", "caocao")
MOLE = ("alakazam", "excadrill")


class MoshouTests(SkillCase):
    def test_a_damage_of_another_kind_is_prevented_and_announced(self) -> None:
        engine = self.scene(DUEL)
        alive = self.harm(engine, "AI1", "P1", 1, kind=DamageKind.SKILL)
        self.assertTrue(alive)
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertIn("胡地的【魔守】防止了这次伤害。", self.texts(engine))

    def test_a_kill_and_a_duel_land(self) -> None:
        engine = self.scene(DUEL)
        self.assertTrue(self.harm(engine, "AI1", "P1", 1, kind=DamageKind.KILL))
        self.assertEqual(self.hp(engine, "P1"), 2)
        engine = self.scene(DUEL)
        self.assertTrue(self.harm(engine, "AI1", "P1", 1, kind=DamageKind.DUEL))
        self.assertEqual(self.hp(engine, "P1"), 2)

    def test_poge_ignores_the_gate_and_draws(self) -> None:
        engine = self.scene(MOLE)
        self.assertTrue(self.harm(engine, "AI1", "P1", 1, kind=DamageKind.SKILL))
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertTrue(any("龙头地鼠" in line and "摸" in line for line in self.texts(engine)))


class QiangnianTests(SkillCase):
    def test_different_colors_take_the_shown_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "negate")
        mark = len(self.texts(engine))
        route = Router({"qiangnian": "yes", "qiangnian:show": "first", "qiangnian:theirs": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "qiangnian"), ("P1", "qiangnian:show"), ("P1", "qiangnian:theirs"),
                                             ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)           # the 杀 alone, no boost
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["negate", "tao"], []))
        self.assertEqual(self.lines(engine, mark), [
            "胡地使用【杀】。",
            "胡地展示【桃】（hearts:3）。",
            "曹操展示【无懈可击】（spades:J）。",
            "胡地发动强念，强念：异色，获得曹操展示的牌。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到胡地造成的1点杀伤害，体力降至3。",
        ])

    def test_the_same_colors_discard_both_and_boost_the_kill(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"qiangnian": "yes", "qiangnian:show": lambda r: option(r, words="桃"),
                        "qiangnian:theirs": lambda r: option(r, words="桃")})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "qiangnian"), ("P1", "qiangnian:show"), ("P1", "qiangnian:theirs"),
                                             ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 2)           # one from the 杀, one the boost
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), ([], []))
        self.assertEqual(self.lines(engine, mark), [
            "胡地使用【杀】。",
            "胡地展示【桃】（hearts:3）。",
            "曹操展示【桃】（hearts:4）。",
            "胡地弃置：【桃】。",
            "曹操弃置：【桃】。",
            "胡地发动强念，强念：同色，此杀对曹操伤害+1。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到胡地造成的2点杀伤害，体力降至2。",
        ])

    def test_where_the_skill_is_declined_nothing_is_shown(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "tao")
        route = Router({"qiangnian": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "qiangnian"), ("AI1", "jianxiong")])
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["tao"], ["tao"]))

    def test_the_skill_is_asked_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "tao", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"qiangnian": "yes", "qiangnian:show": lambda r: option(r, words="桃"),
                        "qiangnian:theirs": lambda r: option(r, words="桃")})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "qiangnian"), 1)

    def test_where_a_hand_is_empty_the_skill_is_not_asked(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        route = Router({"qiangnian": "yes"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "qiangnian"], [])
