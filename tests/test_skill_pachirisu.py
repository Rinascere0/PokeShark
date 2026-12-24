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

    def test_a_wine_that_is_delayed_strengthens_the_next_kill_of_the_turn_it_takes_effect_in(self) -> None:
        """颊囊 delays a 酒 too (2026-12-24, the user's word: 酒的持续时间只有当回合，效果为当回合伤害+1): at the
        start of the hero's next turn it recovers one (a turn has gone by) and the drink takes effect for THAT turn --
        the next 杀 of it deals one more, and only that one.  The once-a-phase count of the drink is spent by the
        delayed one (the draft v0.8.3: 该牌按已使用计，次数照常), so a second 酒 of the same phase is not lawful."""
        engine = self.scene(("pachirisu", "caocao"))
        self.clear_hand(engine)
        wine = self.give(engine, "P1", "jiu")[0]
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.acted(engine, f"play:jiu:{wine}", Router({"jianang": YES}))
        self.assertEqual(self.hp(engine, "P1"), 2)                     # nothing now: the card is void
        self.assertEqual((engine.flag("P1", "jianang"), engine.in_state("P1", "pouch")), ("jiu", True))
        self.assertTrue(engine._jiu_spent("P1"))                       # 次数照常: the phase's 酒 is the delayed one
        self.told(engine, mark, "使用【酒】", "发动颊囊，延迟【酒】的作用", "【酒】失效")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "P1", Router())
        self.assertEqual((self.hp(engine, "P1"), engine.flag("P1", "jianang")), (3, None))
        self.assertTrue("P1" in engine._drunk)                         # the drink of the turn that now begins
        self.told(engine, mark, "经过了一个回合：延迟的【酒】生效", "回复1点体力，当前3/4", "本回合下一张【杀】伤害+1")
        self.equip(engine, "P1", "crossbow")                           # so a second 杀 of the phase is lawful
        kill = self.give(engine, "P1", "sha")[0]
        mark = len(self.texts(engine))
        self.acted(engine, f"play:kill:{kill}:AI1", Router({"flash": PASS}))
        self.assertEqual((self.hp(engine, "AI1"), "P1" in engine._drunk), (2, False))   # 4 - (1 + 1), the drink spent
        self.told(engine, mark, "喝过的【酒】发作，此【杀】伤害+1", "曹操受到咚咚鼠造成的2点杀伤害，体力降至2")
        kill = self.give(engine, "P1", "sha")[0]
        mark = len(self.texts(engine))
        self.acted(engine, f"play:kill:{kill}:AI1", Router({"flash": PASS}))
        self.assertEqual(self.hp(engine, "AI1"), 1)                    # the second 杀 of the turn is plain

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
