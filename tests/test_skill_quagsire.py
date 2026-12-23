"""The skills of 沼王 (quagsire): 迟钝 and 天然."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, Router, SkillCase

DUEL = ("quagsire", "caocao")


class TianranTests(SkillCase):
    def test_what_the_hero_deals_or_takes_is_capped_at_one(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 3)
        self.assertEqual(self.lines(engine, mark), [
            "沼王发动天然，伤害至多为1。",
            "曹操受到沼王造成的1点技能伤害，体力降至3。",
        ])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 3)
        self.assertEqual(self.lines(engine, mark), [
            "沼王发动天然，伤害至多为1。",
            "沼王受到曹操造成的1点技能伤害，体力降至3。",
        ])
        self.assertEqual(self.hp(engine, "P1"), 3)

    def test_the_heros_own_damage_and_the_damage_between_others_stand(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "P1", 3)                          # self-damage: 天然 is silent
        self.assertEqual(self.lines(engine, mark),
                         ["沼王受到沼王造成的3点技能伤害，体力降至1。"])
        self.assertEqual(self.hp(engine, "P1"), 1)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "AI1", 3)                        # two others: 天然 has no say
        self.assertEqual(self.lines(engine, mark),
                         ["曹操受到曹操造成的3点技能伤害，体力降至1。"])
        self.assertEqual(self.hp(engine, "AI1"), 1)


class ChidunTests(SkillCase):
    def test_a_turn_without_damage_lets_the_hero_draw_two_then_discard_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "renwang_shield")                 # the card the discard names
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"chidun": "yes", "chidun:what": "discard", "chidun:discard": FIRST})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "chidun"), ("P1", "chidun:what"), ("P1", "chidun:discard")])
        self.assertEqual(self.lines(engine, mark), ["沼王摸2张牌。", "沼王弃置：【仁王盾】。"])
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)
        self.assertFalse(engine.is_turned_over("P1"))

    def test_the_flip_instead(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)                                   # the draw is the whole hand then
        mark = len(self.texts(engine))
        route = Router({"chidun": "yes", "chidun:what": "flip"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.lines(engine, mark), ["沼王摸2张牌。", "沼王的武将牌翻面。"])
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertTrue(engine.is_turned_over("P1"))

    def test_saying_no_leaves_everything_and_a_turn_with_damage_is_not_asked(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"chidun": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "chidun")])
        self.assertEqual(self.lines(engine, mark), [])
        self.harm(engine, "P1", "AI1", 1)                         # the hero dealt damage this turn
        mark = len(self.texts(engine))
        route = Router({"chidun": "yes"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])
