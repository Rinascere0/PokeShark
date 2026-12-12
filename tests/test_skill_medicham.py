"""The skills of 恰雷姆 (medicham): 冥想."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import Router, SkillCase

DUEL = ("medicham", "caocao")


class MingxiangTests(SkillCase):
    def test_the_first_kill_of_a_turn_deals_one_more_and_turns_the_card_over(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill")
        self.assertEqual((self.hp(engine, "AI1"), engine.is_turned_over("P1")), (2, True))
        self.told(engine, mark, "曹操受到恰雷姆造成的2点杀伤害", "恰雷姆的武将牌翻面")
        self.acted(engine, "play:kill")                         # face down: the next one is an ordinary 杀
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.said(engine, "恰雷姆的武将牌翻面"), 1)

    def test_the_first_damage_taken_in_a_turn_is_whole_and_turns_the_card_over(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual((self.hp(engine, "P1"), engine.is_turned_over("P1")), (2, True))
        self.assertEqual(self.asked(route), [])                  # locked: nothing is asked
        self.harm(engine, "AI1", "P1", 1)                       # face down, but not the first of the turn
        self.assertEqual((self.hp(engine, "P1"), engine.is_turned_over("P1")), (1, True))
        self.told(engine, mark, "受到曹操造成的2点技能伤害", "恰雷姆的武将牌翻面", "受到曹操造成的1点技能伤害")
        self.assertEqual(self.said(engine, "恰雷姆的武将牌翻面"), 1)

    def test_face_down_the_first_damage_of_a_turn_is_one_less_and_turns_the_card_back(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.harm(engine, "AI1", "P1", 1)                       # face up: turns over
        engine.state.turn_number += 1
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 3)
        self.assertEqual((self.hp(engine, "P1"), engine.is_turned_over("P1")), (1, False))
        self.told(engine, mark, "恰雷姆受到曹操造成的2点技能伤害", "恰雷姆的武将牌翻回正面")
        engine._player("P1").hp = 4
        self.harm(engine, "AI1", "P1", 2)                       # the second of the turn is whole
        self.assertEqual(self.hp(engine, "P1"), 2)

    def test_only_a_kill_is_made_more_and_any_damage_dealt_turns_the_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, kind=DamageKind.DUEL)
        self.assertEqual((self.hp(engine, "AI1"), engine.is_turned_over("P1")), (3, True))
        self.told(engine, mark, "曹操受到恰雷姆造成的1点决斗伤害", "恰雷姆的武将牌翻面")
        self.harm(engine, "P1", "AI1", 1)                       # not the first of the turn any more
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.said(engine, "恰雷姆的武将牌翻面"), 1)

    def test_face_down_a_kill_of_one_taken_first_in_a_turn_is_prevented(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "AI1", "sha")
        self.it_is_the_turn_of(engine, "AI1")
        engine.state.turn_number += 1
        engine.turn_over("P1")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", seat="AI1")
        # no damage was taken: the card is not turned back
        self.assertEqual((self.hp(engine, "P1"), engine.is_turned_over("P1")), (4, True))
        self.told(engine, mark, "曹操使用【杀】", "对恰雷姆的伤害被防止")
