"""The skills of 坚果哑铃 (ferrothorn): 铁棘 and 寄生."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase

DUEL = ("ferrothorn", "caocao")
THREE = ("ferrothorn", "caocao", "guanyu")


class TieciTests(SkillCase):
    def test_a_damage_from_another_lays_the_heros_zhong_on_its_source(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1)
        self.assertEqual(self.lines(engine, mark), [
            "坚果哑铃受到曹操造成的1点技能伤害，体力降至2。",
            "坚果哑铃发动铁棘，曹操获得【种】。",
        ])
        self.assertEqual((engine.in_state("AI1", "zhong"), engine.in_state("P1", "zhong")), (True, False))
        self.assertEqual(self.hp(engine, "AI1"), 4)               # no holder: nothing comes back

    def test_the_same_source_is_answered_once_a_turn_and_the_hit_back_comes_the_next_turn(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 1)                         # the 种 is laid on 曹操
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1)
        self.assertEqual(self.lines(engine, mark), ["坚果哑铃受到曹操造成的1点技能伤害，体力降至1。"])
        engine._player("P1").hp = 3                               # the hero lives to answer once more
        engine.state.turn_number += 1
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1)
        self.assertEqual(self.lines(engine, mark), [
            "坚果哑铃受到曹操造成的1点技能伤害，体力降至2。",
            "坚果哑铃发动铁棘，曹操拥有【种】，反伤1点。",
            "曹操受到坚果哑铃造成的1点技能伤害，体力降至3。",
        ])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (3, 2))
        self.assertTrue(engine._player("P1").alive)               # the hit back is no 铁棘 damage: no loop

    def test_a_second_source_the_same_turn_lays_a_zhong_of_its_own(self) -> None:
        engine = self.scene(THREE)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1)
        self.harm(engine, "AI2", "P1", 1)
        self.told(engine, mark, "坚果哑铃发动铁棘，曹操获得【种】。", "坚果哑铃发动铁棘，关羽获得【种】。")
        self.assertEqual((engine.in_state("AI1", "zhong"), engine.in_state("AI2", "zhong")), (True, True))


class JishengTests(SkillCase):
    def test_with_no_holder_a_seat_is_asked_to_take_the_zhong(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"jisheng:give": FIRST})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "jisheng:give")])
        self.assertEqual(self.lines(engine, mark), ["坚果哑铃发动寄生，曹操获得【种】。"])
        self.assertTrue(engine.in_state("AI1", "zhong"))

    def test_a_holder_whose_vigour_is_not_less_loses_one_and_the_hero_heals_one(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 1)                         # 曹操 gains the 种
        self.clear_hand(engine, "AI1")                            # so only the first condition runs
        engine._player("AI1").hp = 4
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])                   # one condition ran: no 乘势 ask
        self.assertEqual(self.lines(engine, mark), [
            "坚果哑铃发动寄生，曹操的体力不小于你：其失去1点体力，你回复1点体力。",
            "曹操失去1点体力（当前3）。",
            "坚果哑铃回复1点体力，当前3/3。",
        ])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))

    def test_a_holder_with_no_fewer_cards_gives_one(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 1)                         # 曹操 gains the 种
        engine._player("AI1").hp = 1                              # less vigour than the hero's 2: ① stands down
        self.give(engine, "AI1", "tao")                           # 5 cards against the hero's 4
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.lines(engine, mark),
                         ["坚果哑铃发动寄生，曹操的手牌数不小于你：你获得其一张手牌。"])
        self.assertEqual((self.hand_count(engine, "P1"), self.hand_count(engine, "AI1")), (5, 4))

    def test_where_both_conditions_run_the_hero_may_strip_the_zhong(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 1)                         # 曹操 gains the 种
        engine._player("AI1").hp = 5
        self.give(engine, "AI1", "tao")
        self.assertTrue(engine.in_state("AI1", "zhong"))
        mark = len(self.texts(engine))
        route = Router({"jisheng": FIRST})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "jisheng")])
        self.assertEqual(self.lines(engine, mark), [
            "坚果哑铃发动寄生，曹操的体力不小于你：其失去1点体力，你回复1点体力。",
            "曹操失去1点体力（当前4）。",
            "坚果哑铃回复1点体力，当前3/3。",
            "坚果哑铃发动寄生，曹操的手牌数不小于你：你获得其一张手牌。",
            "坚果哑铃发动寄生，移除曹操的【种】。",
        ])
        self.assertFalse(engine.in_state("AI1", "zhong"))
