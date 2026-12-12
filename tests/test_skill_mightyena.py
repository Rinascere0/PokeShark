"""The skills of 大狼犬 (mightyena): 战吼 and 贪婪."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase


class ZhanhouTests(SkillCase):
    def test_the_draw_phase_takes_one_card_less_and_the_first_damage_of_the_play_phase_is_one_more(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router({"zhanhou": YES}))
        self.assertEqual(engine.state.turn_number, 5)                       # its next turn: the other seat's was played in between
        self.assertEqual(self.hand_count(engine, "P1"), 1)                  # one card in the draw phase instead of two
        self.assertEqual(engine.flag("P1", "zhanhou"), True)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "duel")
        route = Router({"duel_kill": PASS})
        self.play(engine, "play:kill", route)
        self.play(engine, "play:duel", route)
        self.assertEqual(self.hp(engine, "AI1"), 1)                         # two by the 杀, one by the 决斗: the first damage only
        self.assertEqual(engine.flag("P1", "zhanhou"), None)
        self.told(engine, mark, "大狼犬发动战吼，少摸一张牌，下个出牌阶段造成的第一次伤害+1。", "大狼犬摸了1张牌。",
                   "关羽受到大狼犬造成的2点杀伤害，体力降至2。", "关羽受到大狼犬造成的1点决斗伤害，体力降至1。")

    def test_saying_no_draws_two_and_the_damage_stays(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router({"zhanhou": PASS}))
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(engine.flag("P1", "zhanhou"), None)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.said(engine, "发动战吼"), 0)
        self.told(engine, mark, "大狼犬摸了2张牌。")

    def test_the_bonus_does_not_outlive_the_turn(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.finish_turn(engine, Router({"zhanhou": YES}))
        self.finish_turn(engine, Router())
        self.assertEqual(engine.state.turn_number, 7)
        self.assertEqual(engine.flag("P1", "zhanhou"), None)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hp(engine, "AI1"), 3)                         # an unused bonus is gone with the turn


class TanlanTests(SkillCase):
    def test_it_draws_as_many_cards_as_the_damage_it_dealt(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hand_count(engine, "P1"), 1)
        self.harm(engine, "P1", "AI1", 2, Router())
        self.assertEqual(self.hand_count(engine, "P1"), 3)
        self.told(engine, mark, "关羽受到大狼犬造成的1点杀伤害，体力降至3。", "大狼犬发动贪婪，造成了1点伤害，摸1张牌。", "大狼犬摸1张牌。",
                   "关羽受到大狼犬造成的2点技能伤害，体力降至1。", "大狼犬发动贪婪，造成了2点伤害，摸2张牌。", "大狼犬摸2张牌。")

    def test_nothing_for_damage_taken_or_vigour_lost(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.harm(engine, "AI1", "P1", 1, Router())
        self.drive(engine, engine.lose_hp("P1", 1), Router())
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (1, 0))
        self.assertEqual(self.said(engine, "贪婪"), 0)
