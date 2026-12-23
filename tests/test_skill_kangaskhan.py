"""The skills of 袋龙 (kangaskhan): 蓄气, 气魄, 忍气 and the 轻身 忍气 grants."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, clear_hand, finish_turn, option, top


def two_qi_by_two_turns(engine) -> None:
    """The hero's hand cleared and two of its turns ended with 蓄气 saying yes: it holds two 气 and has 气魄 in the
    play phase of its next turn."""
    clear_hand(engine)
    route = Router({"xuqi": YES, "xuqi:put": FIRST})
    top(engine, "steal")                                      # the card 蓄气 lays is pinned
    finish_turn(engine, route)
    top(engine, "steal")
    finish_turn(engine, route)


class XuqiTests(SkillCase):
    def test_an_unused_turn_ends_with_a_card_drawn_and_laid_as_qi_and_renqi_gained(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.clear_hand(engine)
        self.top(engine, "steal")                                 # the card 蓄气 lays is pinned
        mark = len(self.texts(engine))
        route = Router({"xuqi": YES, "xuqi:put": FIRST})
        self.finish_turn(engine, route)
        self.assertEqual(engine.state.turn_number, 5)                       # the other seat's turn was played in between
        self.assertEqual(len(self.pile(engine, "P1", "qi")), 1)
        self.assertEqual(engine.skills_of("P1"), ("xuqi", "renqi"))
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # one drawn and one laid by 蓄气, two of the draw phase
        self.assertEqual(self.asked(route), [("P1", "xuqi"), ("P1", "xuqi:put")])
        self.told(engine, mark, "袋龙发动蓄气，摸一张牌。", "袋龙摸1张牌。", "袋龙发动蓄气，将【顺手牵羊】", "称为【气】",
                   "袋龙获得【忍气】。", "袋龙的回合结束。")

    def test_saying_no_lays_nothing_and_nothing_is_offered_when_a_card_was_used(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.clear_hand(engine)
        route = Router({"xuqi": PASS})
        self.finish_turn(engine, route)
        self.assertEqual((self.pile(engine, "P1", "qi"), self.hand_count(engine, "P1")), ((), 2))   # the two of its draw phase
        self.assertEqual(engine.skills_of("P1"), ("xuqi",))
        self.assertEqual(self.asked(route), [("P1", "xuqi")])
        engine = self.scene(("kangaskhan", "guanyu"))                         # a card used in the turn: not even asked
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", Router())
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual((self.asked(route), self.pile(engine, "P1", "qi")), ([], ()))

    def test_the_second_qi_brings_qipo_and_takes_renqi(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.clear_hand(engine)
        self.finish_turn(engine, Router({"xuqi": YES, "xuqi:put": FIRST}))
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router({"xuqi": YES, "xuqi:put": FIRST}))
        self.assertEqual(len(self.pile(engine, "P1", "qi")), 2)
        self.assertEqual(engine.skills_of("P1"), ("xuqi", "qipo"))
        self.assertEqual(engine.state.turn_number, 7)
        self.told(engine, mark, "袋龙获得【气魄】。", "袋龙失去【忍气】。")


class QipoTests(SkillCase):
    def test_discarding_a_qi_makes_the_kills_of_the_turn_unavoidable(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        two_qi_by_two_turns(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        qi = self.pile(engine, "P1", "qi")[0]
        mark = len(self.texts(engine))
        self.play(engine, "skill:qipo", Router({"qipo:cost": lambda request: option(request, value=qi)}))
        self.assertEqual(len(self.pile(engine, "P1", "qi")), 1)
        self.assertEqual(engine.skills_of("P1"), ("xuqi", "renqi"))         # one 气 left: 忍气 is had again
        route = Router()
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hand_count(engine, "AI1"), 1)                 # its 闪 is not asked for
        self.assertEqual(self.asked(route), [])
        self.told(engine, mark, "袋龙发动气魄，弃置【顺手牵羊】。", "袋龙发动气魄，本回合使用的【杀】不可被【闪】响应。",
                   "袋龙获得【忍气】。", "袋龙失去【气魄】。", "关羽受到袋龙造成的1点杀伤害，体力降至3。")

    def test_each_kill_of_the_turn_is_unavoidable_though_qipo_is_gone(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        two_qi_by_two_turns(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        self.play(engine, "skill:qipo", Router({"qipo:cost": FIRST}))
        route = Router()
        self.play(engine, "play:kill", route)
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.asked(route), [])

    def test_the_button_is_not_there_without_qi(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.clear_hand(engine)
        self.finish_turn(engine, Router({"xuqi": YES, "xuqi:put": FIRST}))
        self.give(engine, "P1", "sha", "sha")
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:")], [])


class RenqiTests(SkillCase):
    def one_qi_and_the_others_turn(self, engine) -> None:
        """The hero ends a turn with 蓄气 saying yes -- one 气, and 忍气 -- and it is the other seat's turn."""
        self.clear_hand(engine)
        self.finish_turn(engine, Router({"xuqi": YES, "xuqi:put": FIRST}))
        self.it_is_the_turn_of(engine, "AI1")
        self.clear_hand(engine, "AI1")

    def test_dying_discards_the_qi_queues_an_extra_turn_and_brings_the_hero_back(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.one_qi_and_the_others_turn(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 4, Router({"renqi": YES}))
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.pile(engine, "P1", "qi"), ())
        self.assertEqual(engine._extra_turns, ["P1"])
        self.assertTrue(engine.spent("P1", "renqi"))
        self.told(engine, mark, "袋龙受到关羽造成的4点技能伤害，体力降至0。", "袋龙发动忍气，弃置1张【气】，回复至1点体力。", "袋龙的体力变为1。",
                   "袋龙脱离濒死。")
        mark = len(self.texts(engine))
        self.play_on(engine, Router())
        self.assertEqual((engine.state.turn_number, engine.state.current_player_id), (7, "P1"))    # 5 was its own, 6 关羽's
        self.assertEqual(engine._extra_turns, [])
        self.assertEqual(self.hand_count(engine, "P1"), 4)                   # two at turn 5, two in the extra turn
        self.told(engine, mark, "关羽的回合开始。", "关羽的回合结束。", "袋龙的回合开始。", "袋龙摸了2张牌。")

    def test_damage_in_the_extra_turn_lets_the_hero_recover_to_the_top_and_trade_xuqi_for_qingshen(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.one_qi_and_the_others_turn(engine)
        self.harm(engine, "AI1", "P1", 4, Router({"renqi": YES}))
        self.play_on(engine, Router())
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        route = Router()
        self.finish_turn(engine, route)                                     # the reward is the draft's now: no ask
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertEqual(engine.skills_of("P1"), ("renqi", "qingshen"))
        self.assertEqual(engine.flag("P1", "renqi"), None)
        self.assertEqual(engine.state.turn_number, 9)
        self.told(engine, mark, "关羽受到袋龙造成的1点杀伤害，体力降至3。", "袋龙发动忍气，额外回合内造成了伤害，回复至体力上限，失去【蓄气】，获得【轻身】。",
                   "袋龙回复3点体力，当前4/4。", "袋龙失去【蓄气】。", "袋龙获得【轻身】。")

    def test_saying_no_at_dying_leaves_the_hero_dead_and_an_extra_turn_without_damage_changes_nothing(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        self.one_qi_and_the_others_turn(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 4, Router({"renqi": PASS}))
        self.assertFalse(engine._player("P1").alive)
        self.assertEqual(engine._extra_turns, [])
        self.assertFalse(engine.spent("P1", "renqi"))
        self.assertTrue(engine.finished)                                    # a duel ends with the hero
        self.told(engine, mark, "袋龙阵亡，身份公开。", "对局结束：对方胜利。")
        engine = self.scene(("kangaskhan", "guanyu"))                        # its extra turn ends with no damage taken
        self.one_qi_and_the_others_turn(engine)
        self.harm(engine, "AI1", "P1", 4, Router({"renqi": YES}))
        self.play_on(engine, Router())
        self.clear_hand(engine)
        engine._player("P1").hp = 2                                          # the penalty is to leave one vigour
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "xuqi")])                # only 蓄气: no damage was dealt; passed
        self.assertEqual((self.hp(engine, "P1"), engine.skills_of("P1")), (1, ("xuqi", "renqi")))
        self.assertEqual(engine.flag("P1", "renqi"), None)
        self.told(engine, mark, "袋龙发动忍气，额外回合内没有造成伤害，失去1点体力。", "袋龙失去1点体力（当前1）。")


class QingshenTests(SkillCase):
    """轻身 as 忍气 grants it to the hero; its own tests are in the hawlucha module."""

    def test_granted_to_the_hero_it_acts_the_same_outside_the_turn(self) -> None:
        engine = self.scene(("kangaskhan", "guanyu"))
        mark = len(self.texts(engine))
        engine.gain("P1", "qingshen")
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"qingshen": YES})
        self.drive(engine, engine.discard(engine.equipment("P1")), route)
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.assertEqual(self.asked(route), [("P1", "qingshen")])
        self.told(engine, mark, "袋龙获得【轻身】。", "袋龙发动轻身，摸两张牌。", "袋龙摸2张牌。")
