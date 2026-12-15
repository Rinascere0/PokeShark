"""The skills of 顿甲 (donphan): 地震 and 坚硬."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, SEATS, YES, Router, SkillCase

FIVE = ("donphan", "caocao", "simayi", "guanyu", "lvbu")
DUEL = ("donphan", "caocao")


class DizhenTests(SkillCase):
    def test_every_other_player_in_range_takes_a_sourceless_damage_and_the_hero_loses_one(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("AI1").hp = 3                                    # weaker at the moment of activation
        mark = len(self.texts(engine))
        self.acted(engine, "skill:dizhen")
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [3, 2, 3, 3, 4])   # the two across are out of reach
        self.told(engine, mark, "顿甲发动地震，令攻击范围内的角色受到无来源的伤害", "曹操受到无来源造成的1点技能伤害",
                  "关羽受到无来源造成的1点技能伤害", "顿甲失去1点体力（当前3）")
        self.assertTrue(engine.spent("P1", "dizhen"))                                   # once a game
        self.assertNotIn("skill:dizhen", self.action_ids(engine))

    def test_the_hero_loses_nothing_where_nobody_is_poorer_at_the_activation(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.acted(engine, "skill:dizhen")
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [2, 3, 3, 3, 4])
        self.assertFalse([line for line in self.lines(engine, mark) if "失去" in line])

    def test_no_button_where_nobody_is_in_reach(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.equip(engine, "AI1", "jueying")
        self.equip(engine, "AI3", "dilu")                             # both neighbours on a +1 horse
        self.assertEqual([engine.distance("P1", seat) for seat in ("AI1", "AI3")], [2, 2])
        self.assertNotIn("skill:dizhen", self.action_ids(engine))
        self.assertFalse(engine.spent("P1", "dizhen"))

    def test_after_jianying_targets_may_be_spared_and_the_strongest_takes_two(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        self.harm(engine, "AI1", "P1", 2, Router({"jianying": YES}))                    # the source is left at 2
        engine._player("AI3").hp = 3
        mark = len(self.texts(engine))
        route = Router({"dizhen:spare": ("target:AI1",)})
        self.acted(engine, "skill:dizhen", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("P1", "AI1", "AI3")], [1, 2, 1])
        self.assertEqual(self.asked(route), [("P1", "dizhen:spare")])
        self.told(engine, mark, "发动地震", "关羽受到无来源造成的2点技能伤害")
        self.assertIsNone(engine.flag("P1", "dizhen_more"))                              # spent with the use

    def test_where_nobody_is_spared_the_strongest_alone_takes_two(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        self.harm(engine, "AI1", "P1", 2, Router({"jianying": YES}))
        engine._player("AI3").hp = 3
        mark = len(self.texts(engine))
        self.acted(engine, "skill:dizhen", Router({"dizhen:spare": ()}))
        self.assertEqual([self.hp(engine, seat) for seat in ("P1", "AI1", "AI3")], [1, 1, 1])
        self.told(engine, mark, "曹操受到无来源造成的1点技能伤害", "关羽受到无来源造成的2点技能伤害")


class JianyingTests(SkillCase):
    def test_a_damage_of_at_least_the_vigour_is_cancelled_and_the_source_takes_as_much(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"jianying": YES})
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (1, 2))
        self.assertEqual(self.asked(route), [("P1", "jianying")])
        self.assertTrue(engine.spent("P1", "jianying"))
        self.assertTrue(engine.flag("P1", "dizhen_more"))
        self.told(engine, mark, "顿甲发动坚硬，取消这次伤害，将体力降为1，重置【地震】", "顿甲的体力变为1",
                  "曹操受到顿甲造成的2点技能伤害")

    def test_a_smaller_damage_is_taken_and_is_asked_of_nobody(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 3
        route = Router()
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_a_refused_damage_is_dealt_and_the_skill_stays_unused(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 3
        mark = len(self.texts(engine))
        route = Router({"jianying": PASS, "rescue": FIRST})                              # saved by its own 桃
        self.harm(engine, "AI1", "P1", 3, route)
        self.assertEqual(self.asked(route), [("P1", "jianying"), ("P1", "rescue")])
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (1, 0))
        self.assertFalse(engine.spent("P1", "jianying"))
        self.told(engine, mark, "顿甲受到曹操造成的3点技能伤害", "顿甲使用桃救援顿甲", "顿甲脱离濒死")

    def test_it_happens_once_a_game(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao", "tao")
        engine._player("P1").hp = 2
        self.harm(engine, "AI1", "P1", 2, Router({"jianying": YES}))
        engine._player("P1").hp = 3
        route = Router({"rescue": FIRST})
        self.harm(engine, "AI1", "P1", 3, route)
        self.assertEqual(self.asked(route), [("P1", "rescue")])                         # not a second use
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_a_sourceless_damage_is_cancelled_and_nobody_is_hurt_back(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.harm(engine, None, "P1", 2, Router({"jianying": YES}))
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (1, 4))
        self.assertEqual(len(self.lines(engine, mark)), 2)

    def test_dizhen_is_made_unused_again(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.acted(engine, "skill:dizhen")
        self.assertNotIn("skill:dizhen", self.action_ids(engine))
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router({"jianying": YES}))
        self.assertFalse(engine.spent("P1", "dizhen"))
        self.assertIn("skill:dizhen", self.action_ids(engine))
        self.assertIn("顿甲重置地震。", self.lines(engine, mark))
