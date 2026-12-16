"""The skills of 宝石海星 (starmie): 迅星 and 发光."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase
from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

DUEL = ("starmie", "caocao")


class XunxingTests(SkillCase):
    def test_a_kill_that_is_the_first_card_of_the_phase_cannot_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": FIRST})                     # would play the 闪
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("AI1", "flash"), self.asked(route))
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["shan"]))
        self.assertEqual(engine.times_used("P1", "xunxing:cards", "play"), 1)
        self.told(engine, mark, "宝石海星使用【杀】", "曹操受到宝石海星造成的1点杀伤害")

    def test_a_kill_after_another_card_can_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "sha")
        self.give(engine, "AI1", "shan")
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.acted(engine, "equip:", route)
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1", equipment=True)), (4, ["crossbow"]))

    def test_with_a_crossbow_only_the_first_kill_cannot_be_dodged(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.acted(engine, "play:kill", route)
        self.acted(engine, "play:kill", route)
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "flash"], ["AI1"])    # the second only
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))
        self.told(engine, mark, "曹操受到宝石海星造成的1点杀伤害", "曹操打出或视为打出【闪】")
        self.assertEqual(self.said(engine, "宝石海星使用【杀】"), 2)
        self.assertEqual(self.said(engine, "曹操受到宝石海星造成的1点杀伤害"), 1)

    def test_a_kill_it_uses_in_another_players_turn_can_be_dodged(self) -> None:
        engine = self.scene(("caocao", "starmie", "guanyu", "zhangfei", "lvbu"))
        self.clear_hand(engine)
        borrow = self.give(engine, "P1", "borrow_sword")[0]
        self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "sha")
        self.give(engine, "AI2", "shan")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, category="kill"),
                        "AI2:flash": lambda request: option(request, words="闪")})
        # the card names both its seats when it is used: the wielder, then whom its 杀 is aimed at (2026-12-11)
        self.acted(engine, f"play:borrow_sword:{borrow}:AI1:AI2", route)
        self.assertEqual(self.asked(route), [("AI1", "duel_kill"), ("AI2", "flash")])
        self.assertEqual((self.hp(engine, "AI2"), self.kinds(engine, "AI1")), (4, []))
        self.told(engine, mark, "宝石海星以借刀杀人的效果对关羽使用【杀】", "关羽打出或视为打出【闪】")



def the_others(request):
    """Every seat named, none of the pass: whom 发光's hero calls on."""
    return tuple(o.choice_id for o in request.options if o.choice_id != "pass")

class FaguangTests(SkillCase):
    def test_the_hand_is_shown_and_a_player_in_range_may_let_the_hero_draw(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "draw"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan", "sha"])
        self.assertEqual(self.lines(engine, mark), ["宝石海星展示所有手牌：【桃】（hearts:3）、【闪】（hearts:2）。", "宝石海星摸1张牌。"])

    def test_a_player_in_range_may_use_a_kill_at_the_hero(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "sha"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:sha"), ("P1", "flash")])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "AI1")), (2, []))
        self.told(engine, mark, "展示所有手牌", "曹操使用【杀】", "宝石海星受到曹操造成的1点杀伤害")

    def preparing(self, heroes, *hand_of_p1) -> None:
        """A scene in the preparation phase, where a real game fires 发光.  (The scenes stand in the play phase, and
        there 迅星 -- which looks at the play phase alone -- would make the hero's own deemed 杀 one that cannot be
        dodged; in the preparation it does not.)"""
        engine = self.scene(heroes)
        self.clear_hand(engine)
        self.give(engine, "P1", *hand_of_p1)
        engine.state.phase = GamePhase.PREPARATION
        return engine

    def test_a_player_in_range_may_take_a_hand_card_and_the_hero_deems_a_kill_at_it(self) -> None:
        # the draft's ③: the chooser gains a card of the hero's hand, then the HERO is deemed to use a 杀 at the
        # chooser.  Until 2026-12-16 the 杀 went the other way round (the chooser was deemed to use one at the hero)
        engine = self.preparing(DUEL, "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "take",
                        "ask:faguang:take": lambda request: option(request, words="桃")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:take")])          # no 闪 in its hand: it is not asked
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["shan"], ["tao"]))
        self.assertEqual(self.lines(engine, mark), [
            "宝石海星展示所有手牌：【桃】（hearts:3）、【闪】（hearts:2）。",
            "宝石海星发动发光，视为使用【杀】对曹操。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到宝石海星造成的1点杀伤害，体力降至3。"])

    def test_the_chooser_may_dodge_the_deemed_kill_with_a_flash(self) -> None:
        engine = self.preparing(DUEL, "tao", "shan")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "take",
                        "ask:faguang:take": lambda request: option(request, words="桃"),
                        "flash": lambda request: option(request, words="闪")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:take"), ("AI1", "flash")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 4))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["shan"], ["tao"]))
        self.told(engine, mark, "宝石海星发动发光，视为使用【杀】对曹操", "曹操打出或视为打出【闪】")
        self.assertNotIn("曹操受到宝石海星造成的1点杀伤害", " ".join(self.lines(engine, mark)))

    def test_the_deemed_kill_is_a_kill_of_the_hero_s_own_turn_and_counts_as_its_kill_of_the_phase(self) -> None:
        # the draft's 1.2: a 杀 used outside one's own turn does not count toward the play phase's; within the turn
        # nothing is exempt from the count where the skill does not say so -- and 发光's text does not.  So the 杀 it
        # deems in the preparation is the one 杀 of the hero's play phase that turn
        engine = self.preparing(DUEL, "tao", "shan")
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "take",
                        "ask:faguang:take": lambda request: option(request, words="桃")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(engine._kill_uses.get("P1", 0), 1)
        engine.state.phase = GamePhase.PLAY
        self.give(engine, "P1", "sha")
        self.assertEqual([action.action_id for action in engine.available_actions("P1") if action.action_id.startswith("play:kill")], [])
        self.equip(engine, "P1", "crossbow")                           # a 诸葛连弩: no count to keep
        self.assertEqual(len([action for action in engine.available_actions("P1") if action.action_id.startswith("play:kill")]), 1)

    def test_the_chooser_dies_of_the_deemed_kill_at_one_vigour(self) -> None:
        engine = self.preparing(DUEL, "tao", "shan")
        engine._player("AI1").hp = 1
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": "take",
                        "ask:faguang:take": lambda request: option(request, words="桃"),
                        "rescue": lambda request: "pass"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route)[-2:], [("AI1", "ask:faguang:take"), ("AI1", "rescue")])
        self.assertEqual((engine.alive("AI1"), engine.finished, self.hp(engine, "P1")), (False, True, 3))
        self.assertEqual(self.lines(engine, mark)[-3:], ["曹操受到宝石海星造成的1点杀伤害，体力降至0。", "曹操阵亡，身份公开。",
                                                        "对局结束：玩家阵营胜利。"])

    def test_the_third_choice_is_not_offered_where_the_hero_has_no_card_left(self) -> None:
        # nothing can be gained where the ones before took the hero's last card: the choice is not made then
        engine = self.preparing(("starmie", "guanyu", "zhangfei", "zhaoyun", "lvbu"), "tao")
        offered = {}

        def choose(request):
            offered[request.player_id] = [(item.choice_id, item.label) for item in request.options]
            return "take" if any(item.choice_id == "take" for item in request.options) else "draw"

        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": choose})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang"), ("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:take"), ("AI3", "ask:faguang:choose")])
        self.assertEqual(offered, {
            "AI1": [("draw", "令宝石海星摸一张牌"), ("take", "获得宝石海星一张手牌，然后其视为对你使用一张【杀】")],
            "AI3": [("draw", "令宝石海星摸一张牌")]})
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1"), self.hp(engine, "AI1")),
                         (["draw_two"], ["tao"], 3))                 # the hero's hand is the card the second one let it draw
        self.told(engine, mark, "宝石海星发动发光，视为使用【杀】对关羽", "关羽受到宝石海星造成的1点杀伤害", "宝石海星摸1张牌")

    def test_what_a_chooser_that_holds_a_kill_is_offered(self) -> None:
        engine = self.preparing(DUEL, "tao", "shan")
        self.give(engine, "AI1", "sha")
        offered = []

        def choose(request):
            offered.extend((item.choice_id, item.label) for item in request.options)
            return "draw"

        route = Router({"faguang": YES, "faguang:who": the_others, "ask:faguang:choose": choose})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(offered, [("sha", "对宝石海星使用一张【杀】"), ("draw", "令宝石海星摸一张牌"),
                                   ("take", "获得宝石海星一张手牌，然后其视为对你使用一张【杀】")])

    def test_nothing_happens_when_it_says_no_or_has_no_hand(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"faguang": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang")])
        self.assertEqual(self.lines(engine, mark), [])
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        route = Router({"faguang": YES})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])

    def test_only_the_players_in_attack_range_choose(self) -> None:
        engine = self.preparing(("starmie", "guanyu", "zhangfei", "zhaoyun", "lvbu"), "tao", "shan")
        self.give(engine, "AI3", "tao")
        mark = len(self.texts(engine))
        route = Router({"faguang": YES, "faguang:who": the_others,
                        "ask:faguang:choose": lambda request: "draw" if request.player_id == "AI1" else "take",
                        "ask:faguang:take": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([seat for seat, kind in self.asked(route) if kind == "ask:faguang:choose"], ["AI1", "AI3"])
        self.assertEqual([o.choice_id for r in route.asked if r.kind == "faguang:who" for o in r.options if o.choice_id != "pass"],
                         ["target:AI1", "target:AI3"])                      # whom the range reaches, in turn order
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI3")), (["shan", "draw_two"], ["tao", "tao"]))
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI3")), (3, 3))    # the hero whole, the one that took struck
        self.told(engine, mark, "宝石海星摸1张牌", "宝石海星发动发光，视为使用【杀】对赵云", "赵云受到宝石海星造成的1点杀伤害")
