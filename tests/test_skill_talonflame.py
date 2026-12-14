"""The skills of 烈箭隼 (talonflame): 疾风 and 猛攻."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

TABLE = ("talonflame", "guanyu", "lvbu", "machao", "zhaoyun")
"""The table of the scenes: 烈箭隼 with 关羽 and 马超 next to it, 吕布 and 赵云 across."""


class JifengTests(SkillCase):
    def test_at_the_start_and_at_the_end_of_another_players_turn_the_hero_may_use_a_sha_at_it(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"jifeng": YES, "jifeng:card": FIRST})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "jifeng"), ("P1", "jifeng:card")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "烈箭隼使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈箭隼造成的1点杀伤害，体力降至3。")
        # 同一回合限一次: the same turn's end is not asked even with a 杀 in hand
        self.give(engine, "P1", "sha")
        route = Router({"jifeng": YES})
        self.fired(engine, "turn_ended", "AI1", route)
        self.assertEqual(self.asked(route), [])
        # the end of ANOTHER turn is: the second use of the round
        mark = len(self.texts(engine))
        self.give(engine, "AI1", "shan")
        engine.state.turn_number += 1
        route = Router({"jifeng": YES, "jifeng:card": FIRST, "AI1:flash": FIRST})
        self.fired(engine, "turn_ended", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "jifeng"), ("P1", "jifeng:card"), ("AI1", "flash")])
        self.told(engine, mark, "烈箭隼使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽打出或视为打出【闪】。")
        # 每轮限两次: a fresh turn is not asked any more
        self.give(engine, "P1", "sha")
        engine.state.turn_number += 1
        route = Router({"jifeng": YES})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [])                        # twice a round, and it was twice

    def test_nothing_is_asked_at_the_heros_own_turn_without_a_sha_or_for_a_seat_out_of_reach(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"jifeng": YES})
        self.fired(engine, "turn_started", "P1", route)                # its own turn
        self.assertEqual(self.asked(route), [])
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.it_is_the_turn_of(engine, "AI2")
        self.fired(engine, "turn_started", "AI2", route)               # 吕布 is across: out of reach
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha"])
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.it_is_the_turn_of(engine, "AI1")
        self.fired(engine, "turn_ended", "AI1", route)                 # no 杀 in hand
        self.assertEqual(self.asked(route), [])

    def test_saying_no_keeps_the_sha(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"jifeng": PASS})
        self.fired(engine, "turn_ended", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "jifeng")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha"])
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertEqual(self.lines(engine, mark), [])


class MenggongTests(SkillCase):
    def test_the_button_shows_the_hand_uses_the_sha_on_top_and_is_then_spent_for_the_turn(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")                          # a 杀 in hand: there is no button
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:menggong", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan"])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(engine.times_used("P1", "menggong", "round"), 1)
        self.assertTrue(any(action.startswith("skill:menggong") for action in self.action_ids(engine)))
        self.told(engine, mark, "烈箭隼展示所有手牌：【桃】（hearts:3）、【闪】（hearts:2）。", "亮出牌堆顶1张牌：【杀】（spades:7）。",
                  "烈箭隼使用【杀】。", "关羽受到烈箭隼造成的1点杀伤害，体力降至3。")
        # 每轮限两次: the second of the round works, the third does not
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:menggong", Router())
        self.told(engine, mark, "亮出牌堆顶1张牌：【杀】")
        self.assertEqual(engine.times_used("P1", "menggong", "round"), 2)
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:menggong")], [])

    def test_where_the_top_is_no_sha_the_hero_obtains_it(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.top(engine, "tao")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:menggong", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan", "tao"])
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertEqual(self.lines(engine, mark), ["烈箭隼展示所有手牌：【桃】（hearts:3）、【闪】（hearts:2）。",
                                                    "亮出牌堆顶1张牌：【桃】（hearts:4）。",
                                                    "烈箭隼发动猛攻，本轮此技能失效。"])
        # 本轮此技能失效: the round is not over, yet there is no button
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:menggong")], [])
        engine.state.round_number += 1                                 # a new round: it is back
        self.top(engine, "sha")
        self.assertTrue(any(action.startswith("skill:menggong") for action in self.action_ids(engine)))
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel")
        self.top(engine, "tao")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, value="menggong")})
        self.acted(engine, "play:duel", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "duel_kill")])     # nothing left to answer with: not asked again
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan", "tao"])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "亮出牌堆顶1张牌：【桃】（hearts:4）。", "烈箭隼受到关羽造成的1点决斗伤害，体力降至2。")

    def test_as_an_answer_to_a_duel_a_sha_on_top_is_played_at_once(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", "sha")
        self.top(engine, "sha")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"P1:duel_kill": lambda request: option(request, value="menggong")})
        self.acted(engine, "play:duel", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "duel_kill"), ("AI1", "duel_kill")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan"])    # nothing of the hand went
        self.assertEqual(self.hp(engine, "AI1"), 3)                    # 关羽 gave no 杀: the duel came back on it
        self.assertEqual(engine.times_used("P1", "menggong", "round"), 1)
        self.told(engine, mark, "亮出牌堆顶1张牌：【杀】（spades:8）。", "烈箭隼发动【猛攻】，以此牌当【杀】打出。",
                  "烈箭隼为决斗打出第1张【杀】。", "关羽受到烈箭隼造成的1点决斗伤害，体力降至3。")
