"""The skill of 凯鲁迪欧 (keldeo): 神剑 -- the targets of its 杀 answer with a 杀, and the kill that hurts draws."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("keldeo", "caocao")


class ShenjianTests(SkillCase):
    def test_the_marked_target_answers_with_a_kill_and_is_not_hurt(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"shenjian": "yes", "shenjian:target": "first", "AI1:duel_kill": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "shenjian"), ("P1", "shenjian:target"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 4))
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "【杀】已锁定曹操为实际目标。",
            "神剑令曹操改以【杀】响应此【杀】。",
            "曹操为神剑打出【杀】。",
        ])

    def test_a_target_without_a_kill_is_hurt_and_the_kill_draws_when_asked(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"shenjian": "yes", "shenjian:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "shenjian"), ("P1", "shenjian:target"), ("AI1", "duel_kill"),
                                             ("P1", "shenjian"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(len(self.kinds(engine, "P1")), 5)     # the draw came
        self.assertEqual([line for line in self.lines(engine, mark) if "神剑" in line], [
            "凯鲁迪欧发动神剑，神剑：曹操改以【杀】响应。",
            "神剑令曹操改以【杀】响应此【杀】。",
        ])

    def test_the_draw_may_be_declined(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        first = {"said": False}

        def decline_the_draw(request) -> str:
            if request.kind == "shenjian" and first["said"]:
                return "pass"
            first["said"] = True
            return "yes"

        route = Router({"shenjian": decline_the_draw, "shenjian:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "shenjian"), ("P1", "shenjian:target"), ("AI1", "duel_kill"),
                                             ("P1", "shenjian"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(len(self.kinds(engine, "P1")), 4)     # nothing drawn

    def test_where_the_skill_is_declined_the_kill_is_answered_with_a_flash(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        route = Router({"shenjian": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "shenjian"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_the_skill_is_asked_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "sha")
        route = Router({"shenjian": "yes", "shenjian:target": "first", "AI1:duel_kill": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = next(card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha")
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "shenjian"), 2)   # mark + draw, the one kill's
        self.assertEqual(self.hp(engine, "AI1"), 2)            # the second kill is answered as any 杀 is
