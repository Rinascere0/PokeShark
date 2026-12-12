"""The skills of 路卡利欧 (lucario): 波导."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase

DUEL = ("lucario", "caocao")


class BodaoTests(SkillCase):
    def test_it_may_prevent_the_damage_it_is_about_to_deal(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"bodao": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "bodao")])
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertEqual(self.hand_count(engine, "P1"), 1)             # the 杀 was used all the same
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("play:kill")])
        self.told(engine, mark, "路卡利欧使用【杀】", "路卡利欧发动波导，防止了对曹操的伤害")

    def test_the_source_of_a_damage_may_prevent_it_or_let_it_be(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"ask:bodao": YES})
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual(self.asked(route), [("AI1", "ask:bodao")])    # the source is asked, not the hero
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.lines(engine, mark), ["路卡利欧发动波导，曹操防止了这次伤害。"])
        self.harm(engine, "AI1", "P1", 2, Router({"ask:bodao": PASS}))
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_a_sourceless_damage_is_asked_of_nobody_and_a_refused_one_is_dealt(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"ask:bodao": YES, "bodao": YES})
        self.harm(engine, None, "P1", 2, route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual((self.hp(engine, "P1"), len(self.lines(engine, mark))), (1, 1))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"bodao": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "bodao"], ["bodao"])
        self.assertEqual(self.hp(engine, "AI1"), 3)
