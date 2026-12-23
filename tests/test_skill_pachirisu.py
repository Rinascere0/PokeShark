"""The skills of 咚咚鼠 (pachirisu): 颊囊.  The rat was renamed on the draft v0.8.3 (its Dedenne); the id stays."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase


class JianangTests(SkillCase):
    """颊囊: a 桃 or a 无中生有 the hero uses in its own play phase may be delayed; it takes effect, and the hero
    recovers one, at the start of its next turn.  One card is delayed at a time."""

    def test_a_peach_may_be_delayed_and_heals_twice_at_the_start_of_the_next_turn(self) -> None:
        engine = self.scene(("pachirisu", "caocao"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.acted(engine, "play:tao", Router({"jianang": YES}))
        self.assertEqual(self.hp(engine, "P1"), 2)                     # nothing now: the card is void
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual(engine.flag("P1", "jianang"), "tao")
        self.told(engine, mark, "使用【桃】", "发动颊囊，延迟【桃】的作用", "【桃】失效")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "P1", Router())
        self.assertEqual(self.hp(engine, "P1"), 4)                     # one for the turn gone by, one for the 桃
        self.assertIsNone(engine.flag("P1", "jianang"))
        self.told(engine, mark, "经过了一个回合：延迟的【桃】生效", "回复1点体力，当前3/4", "回复1点体力，当前4/4")

    def test_a_draw_two_that_is_delayed_is_drawn_at_the_start_of_the_next_turn(self) -> None:
        engine = self.scene(("pachirisu", "caocao"))
        self.clear_hand(engine)
        self.give(engine, "P1", "draw_two", "sha")
        self.top(engine, "shan", "tao")
        mark = len(self.texts(engine))
        self.acted(engine, "play:draw_two", Router({"jianang": YES}))
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])            # nothing drawn now
        self.assertEqual(engine.flag("P1", "jianang"), "draw_two")
        self.told(engine, mark, "使用【无中生有】", "延迟【无中生有】的作用", "【无中生有】失效")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "P1", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "shan", "tao"])
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertIsNone(engine.flag("P1", "jianang"))
        self.told(engine, mark, "延迟的【无中生有】生效", "摸2张牌")

    def test_declining_lets_the_peach_heal_at_once_and_only_one_card_is_delayed_at_a_time(self) -> None:
        engine = self.scene(("pachirisu", "caocao"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"jianang": PASS})
        self.acted(engine, "play:tao", route)
        self.assertEqual(self.asked(route), [("P1", "jianang")])
        self.assertEqual(self.hp(engine, "P1"), 3)                     # the 桃 healed at once
        self.assertIsNone(engine.flag("P1", "jianang"))
        self.assertEqual(self.said(engine, "颊囊"), 0)
        self.told(engine, mark, "使用【桃】", "回复1点体力，当前3/4")
        self.acted(engine, "play:tao", Router({"jianang": YES}))
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(engine.flag("P1", "jianang"), "tao")
        self.give(engine, "P1", "draw_two")
        self.top(engine, "shan", "steal")   # the two it draws are pinned
        route = Router()
        self.acted(engine, "play:draw_two", route)
        self.assertEqual(self.asked(route), [])                        # a second card is not offered a delay
        self.assertEqual(self.kinds(engine, "P1"), ["shan", "steal"])  # it drew its two at once
        self.assertEqual(engine.flag("P1", "jianang"), "tao")
