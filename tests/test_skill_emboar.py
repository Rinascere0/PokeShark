"""The skills of 炎武王 (emboar): 返拳 and 双刃."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

HEROES = ("emboar", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 炎武王 with 曹操 next to it (the others ask nothing of their own)."""


class FanquanTests(SkillCase):
    """返拳: once a turn, after the damage of another's 杀 the hero may deem a 决斗 used at its source."""

    def test_after_a_kills_damage_the_hero_may_duel_the_source(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "fanquan")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))        # the 杀, then the duel
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "tao"])
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定炎武王为实际目标。",
            "炎武王受到曹操造成的1点杀伤害，体力降至3。",
            "炎武王发动返拳，视为使用【决斗】对曹操。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "曹操未能打出【杀】，受到炎武王造成的1点伤害。",
            "曹操受到炎武王造成的1点决斗伤害，体力降至3。",
        ])

    def test_once_a_turn_and_the_duel_may_be_lost(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        kill = self.give(engine, "AI1", "sha")[0]
        second = self.give(engine, "AI1", "sha")[0]
        answer = self.give(engine, "AI1", "sha")[0]                        # this one goes into the duel
        self.equip(engine, "AI1", "crossbow")                              # two 杀 of the turn
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES, "duel_kill": lambda request: option(request, value=answer)})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "fanquan"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 4))       # no 杀 to answer with
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "曹操为决斗打出第1张【杀】。",
            "炎武王未能打出【杀】，受到曹操造成的1点伤害。",
            "炎武王受到曹操造成的1点决斗伤害，体力降至2。",
        ])
        mark = len(self.texts(engine))
        route = Router({})
        self.acted(engine, f"play:kill:{second}:P1", route, seat="AI1")                 # the turn's strike is spent
        self.assertEqual(self.asked(route), [])                             # once a turn
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_declining_or_a_damage_that_is_no_kills_brings_no_duel(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": PASS})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([("P1", "fanquan")], 4))
        self.assertEqual(self.lines(engine, mark)[-1], "炎武王受到曹操造成的1点杀伤害，体力降至3。")
        self.it_is_the_turn_of(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES})
        self.harm(engine, "AI1", "P1", 1, route)                            # not a 杀's damage
        self.harm(engine, None, "P1", 1, route, kind=DamageKind.KILL)       # nobody's
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([], [
            "炎武王受到曹操造成的1点技能伤害，体力降至2。",
            "炎武王受到无来源造成的1点杀伤害，体力降至1。",
        ]))


class ShuangrenTests(SkillCase):
    """双刃: when the hero's 决斗 names a player, the hero may contend with it; the one with the smaller card takes
    one more from that 决斗."""

    def test_when_the_target_loses_the_contest_the_duels_damage_to_it_is_one_more(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        duel = self.give(engine, "P1", "duel")[0]
        mine = self.give(engine, "P1", "sha", suit="spades")[0]             # seven points
        theirs = self.give(engine, "AI1", "tao")[0]                         # three
        mark = len(self.texts(engine))
        route = Router({"shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs)})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [
            ("P1", "shuangren:pindian"), ("AI1", "ask:shuangren:pindian"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 2))
        self.assertEqual((self.hand_count(engine, "P1"), self.kinds(engine, "AI1")), (1, []))   # the win paid a card
        self.assertEqual((self.zone(engine, mine), self.zone(engine, theirs)), ("discard_pile", "discard_pile"))
        self.assertEqual(engine.flag("P1", "shuangren"), (duel, "AI1"))     # this duel's damage, to the loser
        self.assertEqual(self.lines(engine, mark), [
            "炎武王使用【决斗】。",
            "炎武王发动双刃，与曹操拼点。",
            "炎武王拼点【杀】（spades:7），曹操拼点【桃】（hearts:3）：炎武王胜。",
            "炎武王发动双刃，曹操拼点较小，因此【决斗】受到的伤害+1。",
            "炎武王发动双刃，拼点赢了，摸一张牌。",
            "炎武王摸1张牌。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "曹操未能打出【杀】，受到炎武王造成的1点伤害。",
            "曹操受到炎武王造成的2点决斗伤害，体力降至2。",
        ])

    def test_the_deemed_duel_of_fanquan_asks_the_contest_and_its_plus_one_binds_without_a_card(self) -> None:
        # 双刃 hears the duel of 返拳 too, the one with no card of its own (2026-12-22, the user's word): the +1
        # binds to the target alone, there being no card to bind it to
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.give(engine, "AI1", "tao", "tao")
        kill = self.give(engine, "AI1", "sha")[0]
        mine = self.give(engine, "P1", "negate")[0]
        theirs = self.give(engine, "AI1", "tao")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES,
                        "shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs)})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [
            ("P1", "fanquan"), ("P1", "shuangren:pindian"), ("AI1", "ask:shuangren:pindian")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 2))   # the 杀, then the deemed duel's 2
        self.assertEqual(engine.flag("P1", "shuangren"), (None, "AI1"))     # no card of its own: the target alone
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定炎武王为实际目标。",
            "炎武王受到曹操造成的1点杀伤害，体力降至3。",
            "炎武王发动返拳，视为使用【决斗】对曹操。",
            "炎武王发动双刃，与曹操拼点。",
            "炎武王拼点【无懈可击】（spades:J），曹操拼点【桃】（hearts:8）：炎武王胜。",
            "炎武王发动双刃，曹操拼点较小，因此【决斗】受到的伤害+1。",
            "炎武王发动双刃，拼点赢了，摸一张牌。",
            "炎武王摸1张牌。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "曹操未能打出【杀】，受到炎武王造成的1点伤害。",
            "曹操受到炎武王造成的2点决斗伤害，体力降至2。",
        ])

    def test_when_the_hero_loses_the_contest_its_damage_from_the_duel_is_one_more(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        mine = self.give(engine, "P1", "tao")[0]                             # three points
        theirs = self.give(engine, "AI1", "sha", suit="spades")[0]          # seven
        answer = self.give(engine, "AI1", "sha")[0]
        mark = len(self.texts(engine))
        route = Router({"shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs),
                        "duel_kill": lambda request: option(request, value=answer)})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [
            ("P1", "shuangren:pindian"), ("AI1", "ask:shuangren:pindian"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 4))
        self.told(engine, mark, "炎武王拼点【桃】（hearts:3），曹操拼点【杀】（spades:7）：曹操胜",
                  "炎武王拼点较小，因此【决斗】受到的伤害+1", "炎武王未能打出【杀】，受到曹操造成的1点伤害",
                  "炎武王受到曹操造成的2点决斗伤害，体力降至2")

    def test_declining_a_target_without_cards_or_a_card_that_is_no_duel_brings_no_contest(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", "tao")
        self.give(engine, "AI1", "tao")
        route = Router({"shuangren:pindian": PASS})
        self.acted(engine, "play:duel", route)
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")),
                         ([("P1", "shuangren:pindian"), ("AI1", "jianxiong")], 3))
        self.assertEqual(self.said(engine, "拼点"), 0)
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        route = Router({"shuangren:pindian": FIRST})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # no card to contend with
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"shuangren:pindian": FIRST, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong")])         # a 杀 is no 决斗

    def test_a_cut_card_is_not_named_in_the_contest(self) -> None:
        """A card marked 切裂 (猫鼬斩's 撕裂) stays with its holder, so it is not named in a contest.  A target whose
        only card it is has nothing to name: the hero is not asked.  Beside a card that can be named, that one alone
        is offered -- on either side."""
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", "sha")
        cut = self.give(engine, "AI1", "tao")[0]
        engine.set_flag("AI1", "cut_card", cut)
        route = Router({"shuangren:pindian": FIRST})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # no card to contend with
        self.assertEqual(self.said(engine, "拼点"), 0)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["tao"]))
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        my_cut, mine = self.give(engine, "P1", "sha", "sha")
        their_cut, theirs = self.give(engine, "AI1", "tao", "tao")
        engine.set_flag("P1", "cut_card", my_cut)
        engine.set_flag("AI1", "cut_card", their_cut)
        self.top(engine, "draw_two")                              # the card the pindian winner draws is pinned
        route = Router({"shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs)})
        self.acted(engine, "play:duel", route)
        self.assertEqual([(request.kind, [item.choice_id for item in request.options]) for request in route.asked], [
            ("shuangren:pindian", ["pass", "pindian:" + mine]),          # 不拼点, then the card that can be named
            ("ask:shuangren:pindian", ["pindian:" + theirs]), ("jianxiong", ["take", "pass"])])
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["sha", "draw_two"], ["tao"]))
