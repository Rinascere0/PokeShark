"""The skills of 大狼犬 (mightyena): 战吼 and 贪婪."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase


class ZhanhouTests(SkillCase):
    def test_a_card_paid_at_the_plays_start_makes_the_first_damage_of_the_phase_one_more(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "shan", "sha", "sha", "duel")
        mark = len(self.texts(engine))
        self.fired(engine, "play_started", "P1", Router({"zhanhou": YES, "zhanhou:cost": FIRST}))
        self.assertEqual((self.hand_count(engine, "P1"), engine.flag("P1", "zhanhou")), (3, True))
        self.equip(engine, "P1", "crossbow")
        route = Router({"duel_kill": PASS})
        self.play(engine, "play:kill", route)
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 1)                         # two by the first 杀, one after: the first damage only
        self.assertEqual(engine.flag("P1", "zhanhou"), None)
        self.play(engine, "play:duel", route)
        self.told(engine, mark, "大狼犬发动战吼，弃置【闪】。", "大狼犬发动战吼，弃置一张牌，本阶段下一次造成的伤害+1。",
                  "关羽受到大狼犬造成的2点杀伤害，体力降至2。", "关羽受到大狼犬造成的1点杀伤害，体力降至1。",
                  "关羽受到大狼犬造成的1点决斗伤害，体力降至0。")

    def test_saying_no_pays_nothing_and_the_damage_stays(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "shan", "sha")
        mark = len(self.texts(engine))
        self.fired(engine, "play_started", "P1", Router({"zhanhou": PASS}))
        self.assertEqual((self.hand_count(engine, "P1"), engine.flag("P1", "zhanhou")), (2, None))
        self.assertEqual(self.lines(engine, mark), [])
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.said(engine, "发动战吼"), 0)

    def test_the_bonus_does_not_outlive_the_turn(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "shan")
        self.fired(engine, "play_started", "P1", Router({"zhanhou": YES, "zhanhou:cost": FIRST}))
        self.assertEqual(engine.flag("P1", "zhanhou"), True)
        self.finish_turn(engine, Router())
        self.assertEqual(engine.flag("P1", "zhanhou"), None)                # an unused bonus is gone with the turn
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_nothing_is_asked_without_a_card_to_pay(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        route = Router({"zhanhou": YES})
        self.fired(engine, "play_started", "P1", route)
        self.assertEqual(self.asked(route), [])


class TanlanTests(SkillCase):
    def test_it_draws_as_many_cards_as_the_damage_it_dealt_up_to_two_a_turn(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.hand_count(engine, "P1"), 1)                  # one card for one damage
        self.harm(engine, "P1", "AI1", 2, Router())
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # two dealt, one more: the cap is two a turn
        self.harm(engine, "P1", "AI1", 1, Router())
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # the cap is spent
        self.told(engine, mark, "大狼犬发动贪婪，造成了1点伤害，摸1张牌。", "大狼犬摸1张牌。",
                  "大狼犬发动贪婪，造成了2点伤害，摸1张牌。", "大狼犬摸1张牌。")

    def test_nothing_for_damage_taken_vigour_lost_or_self_dealt(self) -> None:
        engine = self.scene(("mightyena", "guanyu"))
        self.clear_hand(engine)
        self.harm(engine, "AI1", "P1", 1, Router())
        self.drive(engine, engine.lose_hp("P1", 1), Router())
        self.harm(engine, "P1", "P1", 1, Router())                          # not another character's damage
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (0, 0))
        self.assertEqual(self.said(engine, "贪婪"), 0)
