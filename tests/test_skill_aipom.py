"""The skills of 长尾怪手 (aipom): 珍藏."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option


class ZhencangTests(SkillCase):
    def test_a_card_another_player_throws_away_comes_back_and_another_is_thrown_away(self) -> None:
        engine = self.scene(("aipom", "guanyu"))
        self.clear_hand(engine)
        tao, _ = self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"dismantle_area": "hand", "zhencang": YES,
                        "zhencang:discard": lambda request: option(request, value=tao)})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])  # the 杀 that was thrown away came back; the 桃 went for it
        self.assertEqual(self.hand_count(engine, "AI1"), 0)
        self.assertEqual(self.asked(route), [("AI1", "dismantle_area"), ("P1", "zhencang"), ("P1", "zhencang:discard")])
        self.told(engine, mark, "发动珍藏，获得【杀】（spades:7）", "发动珍藏，弃置【桃】", "过河拆桥弃置长尾怪手的一张隐藏手牌")

    def test_saying_no_leaves_the_card_where_it_went(self) -> None:
        engine = self.scene(("aipom", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"dismantle_area": "hand", "zhencang": PASS})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.asked(route), [("AI1", "dismantle_area"), ("P1", "zhencang")])
        self.told(engine, mark, "过河拆桥弃置长尾怪手的一张隐藏手牌")
        self.assertEqual([line for line in self.lines(engine, mark) if "珍藏" in line], [])

    def test_a_card_used_is_not_a_loss_and_the_skill_is_not_asked(self) -> None:
        engine = self.scene(("aipom", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        route = Router()
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.said(engine, "发动珍藏"), 0)
