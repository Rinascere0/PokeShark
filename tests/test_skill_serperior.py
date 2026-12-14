"""The skills of 君主蛇 (serperior): 孤僻."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase, option


class GupiTests(SkillCase):
    def test_a_card_lost_outside_the_turn_makes_the_hero_draw_two(self) -> None:
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.it_is_the_turn_of(engine, "AI1")
        self.give(engine, "AI1", "dismantle")
        mark = len(self.texts(engine))
        self.play(engine, "play:dismantle", Router(), seat="AI1")
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # one taken, two drawn
        self.assertEqual(self.said(engine, "孤僻"), 1)                      # said once: the cards drawn do not make it discard
        self.told(engine, mark, "关羽使用【过河拆桥】。", "君主蛇发动孤僻，失去【桃】", "摸两张牌。", "君主蛇摸2张牌。",
                   "过河拆桥弃置君主蛇的【桃】。")

    def test_a_card_obtained_outside_the_turn_makes_the_hero_discard_two(self) -> None:
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.it_is_the_turn_of(engine, "AI1")
        self.give(engine, "AI1", "harvest")
        mark = len(self.texts(engine))
        route = Router()
        self.play(engine, "play:harvest", route, seat="AI1")
        self.assertEqual(self.hand_count(engine, "P1"), 0)                  # the 桃 and the card of the 五谷丰登
        self.assertEqual(self.said(engine, "摸2张牌"), 0)                   # the discards draw nothing
        self.assertEqual(self.asked(route)[-2:], [("P1", "harvest_pick"), ("P1", "gupi:discard")])
        self.told(engine, mark, "君主蛇从五谷丰登中取得一张牌。", "君主蛇发动孤僻，回合外获得牌，弃置2张牌。")

    def test_each_effect_acts_twice_a_turn_at_most(self) -> None:
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        cards = self.give(engine, "AI1", "tao", "tao", "tao", "tao", "tao", "tao")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router()
        for card in cards:
            self.drive(engine, engine.obtain("P1", (card,)), route)         # three gains: two of them cost two cards
        self.assertEqual(len([item for item in self.asked(route) if item[1] == "gupi:discard"]), 2)
        self.assertEqual(self.said(engine, "回合外获得牌"), 2)
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao", "tao", "tao", "tao", "tao")
        self.it_is_the_turn_of(engine, "AI1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "dismantle", "dismantle", "dismantle", "dismantle")
        for _ in range(4):                                                  # four losses: two of them draw two
            self.play(engine, "play:dismantle", Router(), seat="AI1")
        self.assertEqual(self.said(engine, "摸两张牌"), 2)
        self.assertEqual(self.hand_count(engine, "P1"), 6)                  # six, four lost, four drawn

    def test_nothing_happens_in_its_own_turn_or_for_a_card_played_outside_the_turn(self) -> None:
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "draw_two")
        route = Router()
        self.play(engine, "play:draw_two", route)                            # a card obtained in its own turn is no gain
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.drive(engine, engine.discard(engine.hand("P1")[:1]), route)     # and one discarded in it no loss
        self.assertEqual(self.hand_count(engine, "P1"), 1)
        self.assertEqual((self.asked(route), self.said(engine, "孤僻")), ([], 0))
        engine = self.scene(("serperior", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "shan")
        self.it_is_the_turn_of(engine, "AI1")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪")}), seat="AI1")
        self.assertEqual((self.hand_count(engine, "P1"), self.said(engine, "孤僻")), (0, 0))   # a 闪 played is no loss
        self.told(engine, mark, "君主蛇打出或视为打出【闪】。")
