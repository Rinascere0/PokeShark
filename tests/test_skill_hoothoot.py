"""The skills of 猫头夜鹰 (hoothoot): 不眠."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("hoothoot", "caocao")


class BumianTests(SkillCase):
    def test_cards_are_turned_over_until_a_usable_one_comes_and_that_one_is_taken(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "shan", "tao")
        shan, tao, sha = self.top(engine, "shan", "tao", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:bumian", route)
        self.assertEqual(self.asked(route), [])                        # nothing is asked: the card decides
        self.assertEqual(self.kinds(engine, "P1"), ["shan", "tao", "sha"])
        self.assertEqual([self.zone(engine, card) for card in (shan, tao, sha)],
                         ["discard_pile", "discard_pile", "P1.hand"])
        self.told(engine, mark, "猫头夜鹰展示所有手牌", "亮出【闪】（hearts:2）", "亮出【桃】（hearts:4）", "亮出【杀】（spades:7）",
                  "获得【杀】（spades:7），其余2张置入弃牌堆")
        self.assertNotIn("skill:bumian", self.action_ids(engine))      # once a play phase
        self.assertEqual(engine.times_used("P1", "bumian", "play"), 1)

    def test_a_hand_with_a_usable_card_is_only_shown_and_the_skill_is_used_up(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2                                   # the 桃 could be used now
        sha, = self.top(engine, "sha")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:bumian", Router())
        self.assertEqual(self.lines(engine, mark), ["猫头夜鹰展示所有手牌：【桃】（hearts:3）。", "猫头夜鹰发动不眠，其中有当前可以使用的牌。"])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.zone(engine, sha), "draw_pile")
        self.assertNotIn("skill:bumian", self.action_ids(engine))

    def test_with_no_hand_the_cards_are_turned_over_at_once(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        shan, duel = self.top(engine, "shan", "duel")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:bumian", Router())
        self.assertEqual(self.lines(engine, mark), ["猫头夜鹰发动不眠，亮出【闪】（hearts:2）。", "猫头夜鹰发动不眠，亮出【决斗】（spades:A）。",
                                                    "猫头夜鹰发动不眠，获得【决斗】（spades:A），其余1张置入弃牌堆。"])
        self.assertEqual((self.kinds(engine, "P1"), self.zone(engine, shan), self.zone(engine, duel)),
                         (["duel"], "discard_pile", "P1.hand"))
