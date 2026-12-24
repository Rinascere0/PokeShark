"""The skills of 伊裴尔塔尔 (yveltal): 归天 and the limited 黑翼."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, option

KALOS = ("yveltal", "caocao", "caocao", "caocao", "xerneas")        # 哲尔尼亚斯 sits out of reach, at AI4


class GuitianTests(SkillCase):
    def test_wounded_it_heals_and_takes_a_card_from_the_weaker(self) -> None:
        engine = self.scene(KALOS)
        self.harm(engine, None, "P1", 1, None)   # 体力不满: 3 of 4
        self.harm(engine, None, "AI1", 1, None)
        self.clear_hand(engine, "AI1")
        theirs = self.give(engine, "AI1", "tao")[0]
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, None)   # 伊裴尔塔尔 3, 曹操 2: the first blow of the turn
        self.told(engine, mark, "发动归天，体力不满，回复1点体力", "体力值大于曹操，获得其一张手牌")
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)
        self.assertNotIn(theirs, self.cards(engine, "AI1"))

    def test_once_a_turn(self) -> None:
        engine = self.scene(KALOS)
        self.harm(engine, None, "P1", 1, None)
        self.give(engine, "AI1", "tao", "shan")
        self.harm(engine, "P1", "AI1", 1, None)   # the first blow: 归天 acts
        self.assertEqual(self.hp(engine, "P1"), 4)
        mark = len(self.texts(engine))
        self.harm(engine, None, "P1", 1, None)    # wounded again, within the same turn
        self.harm(engine, "P1", "AI1", 1, None)   # the second blow: nothing
        self.assertEqual([line for line in self.lines(engine, mark) if "归天" in line], [])
        self.assertEqual(self.hp(engine, "P1"), 3)

    def test_unwounded_and_not_above_the_target_the_turn_is_spent_all_the_same(self) -> None:
        engine = self.scene(KALOS)
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "shan", "shan", "shan")
        engine._player("AI1").max_hp = 5
        engine.set_hp("AI1", 5)
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, None)   # whole, and 4 against 4 after the blow: neither of the two
        self.assertEqual([line for line in self.lines(engine, mark) if "归天" in line], [])
        self.assertEqual(engine.times_used("P1", "guitian", "turn"), 1)


class HeiyiTests(SkillCase):
    def test_dying_it_asks_a_seat_for_a_peach_and_the_peach_saves_it(self) -> None:
        engine = self.scene(KALOS)
        self.give(engine, "AI2", "tao")
        mark = len(self.texts(engine))
        route = Router({
            "heiyi": YES,
            "heiyi:who": lambda r: (option(r, value="AI2"),),
            "ask:heiyi:pay": lambda r: option(r, category="give"),
            "rescue": lambda r: option(r, category="peach"),   # the 桃 that was got is what the rescue is asked with
        })
        self.harm(engine, "AI1", "P1", 4, route)
        self.told(engine, mark, "曹操发动黑翼，将【桃】交给伊裴尔塔尔。", "收到1张【桃】，可用于救援自己", "脱离濒死")
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertTrue(engine.spent("P1", "heiyi"))

    def test_a_seat_with_no_peach_takes_the_blow(self) -> None:
        engine = self.scene(KALOS)
        self.clear_hand(engine, "AI2")
        mark = len(self.texts(engine))
        route = Router({
            "heiyi": YES,
            "heiyi:who": lambda r: (option(r, value="AI2"),),
        })
        self.harm(engine, "AI1", "P1", 4, route)
        self.told(engine, mark, "曹操受到伊裴尔塔尔造成的1点技能伤害", "发动归天", "脱离濒死")
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI2")), (1, 3))

    def test_declined_the_seat_dies_as_it_would(self) -> None:
        engine = self.scene(KALOS)
        self.give(engine, "AI2", "tao")
        mark = len(self.texts(engine))
        route = Router({"heiyi": "pass", "rescue": "pass"})
        self.assertFalse(self.harm(engine, "AI1", "P1", 4, route))
        self.assertEqual([line for line in self.lines(engine, mark) if "黑翼" in line], [])
        self.assertFalse(engine.spent("P1", "heiyi"))
