"""The skills of 天蝎王 (gliscor): 毒刺, 中毒 and the 毒疗 it holds."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

DUEL = ("gliscor", "caocao")


class DuciTests(SkillCase):
    def test_the_game_begins_with_the_poison_and_a_damage_moves_it_its_skill_with_it(self) -> None:
        engine = self.scene(DUEL)
        self.assertEqual((engine.in_state("P1", "du"), engine.flag("P1", "zhongdu_side")), (True, "yang"))
        self.assertIn("zhongdu", engine.skills_of("P1"))
        mark = len(self.texts(engine))
        route = Router({"duci": YES})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "duci")])
        self.assertEqual((engine.in_state("P1", "du"), engine.in_state("AI1", "du")), (False, True))
        self.assertNotIn("zhongdu", engine.skills_of("P1"))
        self.assertIn("zhongdu", engine.skills_of("AI1"))
        self.assertEqual(engine.flag("AI1", "zhongdu_side"), "yang")     # the side travels with the 毒
        self.told(engine, mark, "天蝎王失去【中毒】。", "天蝎王发动毒刺，将【毒】转移给曹操。")

    def test_it_is_once_a_turn_and_takes_the_poison_back_from_its_holder(self) -> None:
        engine = self.scene(DUEL)
        route = Router({"duci": YES})
        self.harm(engine, "P1", "AI1", 1, route)
        route = Router({"duci": YES})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "duci"], [])   # once a turn
        engine.state.turn_number += 1
        route = Router({"duci": YES})
        self.harm(engine, "AI1", "P1", 1, route)                        # the holder's damage on the hero
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "duci"], ["duci"])
        self.assertEqual((engine.in_state("AI1", "du"), engine.in_state("P1", "du")), (False, True))
        self.told(engine, 0, "将【毒】收回至自己")


class ZhongduTests(SkillCase):
    def test_yang_asks_for_a_hand_card_and_losses_vigour_where_there_is_none_or_it_is_declined(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "P1", "AI1", 1, Router({"duci": YES}))        # the poison moves first
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"zhongdu:pay": PASS})
        self.fired(engine, "preparation", "AI1", route)
        self.assertEqual(self.lines(engine, mark), ["曹操发动中毒，阳：失去1点体力。", "曹操失去1点体力（当前2）。"])
        self.assertEqual(engine.flag("AI1", "zhongdu_side"), "yin")     # the sides switch after it resolved
        engine = self.scene(DUEL)
        self.harm(engine, "P1", "AI1", 1, Router({"duci": YES}))        # the poison moves here too
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"zhongdu:pay": FIRST})
        self.fired(engine, "preparation", "AI1", route)
        self.assertEqual(self.lines(engine, mark), ["曹操发动中毒，阳：弃置【桃】（hearts:3）。", "曹操弃置：【桃】。"])
        self.assertEqual((self.hand_count(engine, "AI1"), self.hp(engine, "AI1")), (0, 3))
        self.assertEqual(engine.flag("AI1", "zhongdu_side"), "yin")

    def test_yin_asks_for_an_equipment_card(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "P1", "AI1", 1, Router({"duci": YES}))
        engine.set_flag("AI1", "zhongdu_side", "yin")                   # the yin side under test
        crossbow = self.equip(engine, "AI1", "crossbow")[0]
        mark = len(self.texts(engine))
        route = Router({"zhongdu:pay": FIRST})
        self.fired(engine, "preparation", "AI1", route)
        self.assertEqual(self.lines(engine, mark), ["曹操发动中毒，阴：弃置【诸葛连弩】（clubs:A）。",
                                                    "曹操弃置：【诸葛连弩】。"])
        self.assertNotIn(crossbow, self.cards(engine, "AI1"))
        self.assertEqual(engine.flag("AI1", "zhongdu_side"), "yang")

    def test_the_heros_poison_heals_instead(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"duliao": YES, "duliao:take": FIRST})
        self.fired(engine, "preparation", "P1", route)                  # the hero holds the 毒: 毒疗, no ask
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), ["天蝎王发动毒疗，【中毒】（阳）：摸一张牌。", "天蝎王摸1张牌。"])
        self.assertEqual(engine.flag("P1", "zhongdu_side"), "yin")
        mark = len(self.texts(engine))
        crossbow = self.equip(engine, "AI1", "crossbow")[0]
        self.fired(engine, "preparation", "P1", route)                  # yin now: the take of 毒疗
        self.assertEqual(self.lines(engine, mark), ["天蝎王发动毒疗，获得【诸葛连弩】（clubs:A）。"])
        self.assertNotIn(crossbow, self.cards(engine, "AI1"))
        self.assertIn(crossbow, self.cards(engine, "P1"))
