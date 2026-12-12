"""The skills of 炎武王 (emboar): 返拳 and 双刃."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

HEROES = ("emboar", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 炎武王 with 曹操 next to it (the others ask nothing of their own)."""


class FanquanTests(SkillCase):
    """返拳: after the damage of a 杀 the hero may drop a card of its areas to use a 决斗 at the source."""

    def test_after_a_kills_damage_the_hero_may_drop_a_card_and_duel_the_source(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES, "fanquan:cost": FIRST})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "fanquan"), ("P1", "fanquan:cost")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))        # the 杀, then the duel
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["tao"], []))
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定炎武王为实际目标。",
            "炎武王受到曹操造成的1点杀伤害，体力降至3。",
            "炎武王发动返拳，弃置【桃】。",
            "炎武王发动返拳，视为使用【决斗】对曹操。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "曹操未能打出【杀】，受到炎武王造成的1点伤害。",
            "曹操受到炎武王造成的1点决斗伤害，体力降至3。",
        ])

    def test_the_duel_is_played_as_any_duel_and_the_hero_may_lose_it(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        kill = self.give(engine, "AI1", "sha")[0]
        answer = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fanquan": YES, "fanquan:cost": FIRST,
                        "duel_kill": lambda request: option(request, value=answer)})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "fanquan"), ("P1", "fanquan:cost"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 4))       # no 杀 to answer with
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "曹操为决斗打出第1张【杀】。",
            "炎武王未能打出【杀】，受到曹操造成的1点伤害。",
            "炎武王受到曹操造成的1点决斗伤害，体力降至2。",
        ])

    def test_declining_or_a_damage_that_is_no_kills_or_with_nothing_to_drop_brings_no_duel(self) -> None:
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
        engine = self.scene(HEROES)
        self.clear_hand(engine)                                             # nothing to drop
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"fanquan": YES})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [])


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
        route = Router({"shuangren": YES, "shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs)})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [
            ("P1", "shuangren"), ("P1", "shuangren:pindian"), ("AI1", "ask:shuangren:pindian"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 2))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), ([], []))
        self.assertEqual((self.zone(engine, mine), self.zone(engine, theirs)), ("discard_pile", "discard_pile"))
        self.assertEqual(engine.flag("P1", "shuangren"), (duel, "AI1"))     # this duel's damage, to the loser
        self.assertEqual(self.lines(engine, mark), [
            "炎武王使用【决斗】。",
            "炎武王发动双刃，与曹操拼点。",
            "炎武王拼点【杀】（spades:7），曹操拼点【桃】（hearts:3）：炎武王胜。",
            "炎武王发动双刃，曹操拼点较小，因此【决斗】受到的伤害+1。",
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
        route = Router({"shuangren": YES, "shuangren:pindian": lambda request: option(request, value=mine),
                        "ask:shuangren:pindian": lambda request: option(request, value=theirs),
                        "duel_kill": lambda request: option(request, value=answer)})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [
            ("P1", "shuangren"), ("P1", "shuangren:pindian"), ("AI1", "ask:shuangren:pindian"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 4))
        self.told(engine, mark, "炎武王拼点【桃】（hearts:3），曹操拼点【杀】（spades:7）：曹操胜",
                  "炎武王拼点较小，因此【决斗】受到的伤害+1", "炎武王未能打出【杀】，受到曹操造成的1点伤害",
                  "炎武王受到曹操造成的2点决斗伤害，体力降至2")

    def test_declining_a_target_without_cards_or_a_card_that_is_no_duel_brings_no_contest(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", "tao")
        self.give(engine, "AI1", "tao")
        route = Router({"shuangren": PASS})
        self.acted(engine, "play:duel", route)
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([("P1", "shuangren"), ("AI1", "jianxiong")], 3))
        self.assertEqual(self.said(engine, "拼点"), 0)
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        route = Router({"shuangren": YES})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # no card to contend with
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"shuangren": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # a 杀 is no 决斗
