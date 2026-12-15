"""The skills of 玛狃拉 (weavile): 佯攻 and 压迫."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase, option

HEROES = ("weavile", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 玛狃拉 with 曹操 next to it (the others ask nothing of their own)."""


class YanggongTests(SkillCase):
    """佯攻: once a play phase the hero declares a hand card face down as a 杀 at a seat in its attack range.  A false
    杀 the target dodges becomes true and hits, and is not counted as the phase's 杀; a false one nobody dodges fails
    and is counted; a true one is settled as the 杀 it is, and counted."""

    def test_a_false_kill_that_is_dodged_becomes_true_hits_and_is_not_counted(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        tao = self.give(engine, "P1", "tao")[0]
        self.give(engine, "P1", "sha", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=tao),
                        "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "yanggong:card"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), self.kinds(engine, "AI1")),
                         (3, ["sha", "sha"], []))
        self.assertEqual(self.lines(engine, mark), [
            "玛狃拉发动佯攻，将一张牌背面朝上声明为【杀】对曹操使用。",
            "曹操打出或视为打出【闪】。",
            "玛狃拉展示【桃】（hearts:3）。",
            "玛狃拉发动佯攻，此【杀】为假且目标响应了：变为真并仍然有效，不计入使用次数。",
            "玛狃拉发动佯攻，使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到玛狃拉造成的1点杀伤害，体力降至3。",
        ])
        self.acted(engine, "play:kill", Router())                     # the 杀 of the phase is still to use
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (2, ["sha"]))
        self.assertEqual(self.action_ids(engine), [])                  # and then nothing: the feint was the phase's

    def test_a_false_kill_that_nobody_dodges_fails_and_is_counted(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        tao = self.give(engine, "P1", "tao")[0]
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=tao)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "yanggong:card"), ("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (4, ["sha", "sha"]))
        self.assertEqual(self.zone(engine, tao), "discard_pile")
        self.assertEqual(self.action_ids(engine), [])                  # the 杀 of the phase is spent on it
        self.assertEqual(self.lines(engine, mark), [
            "玛狃拉发动佯攻，将一张牌背面朝上声明为【杀】对曹操使用。",
            "玛狃拉展示【桃】（hearts:3）。",
            "玛狃拉发动佯攻，此【杀】为假且目标未响应：此牌失效，且计入使用次数。",
        ])

    def test_a_true_kill_is_settled_as_a_kill_and_counted_whatever_came_of_it(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        kill = self.give(engine, "P1", "sha")[0]
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=kill),
                        "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1"), self.action_ids(engine)), (4, [], []))
        self.assertEqual(self.lines(engine, mark), [
            "玛狃拉发动佯攻，将一张牌背面朝上声明为【杀】对曹操使用。",
            "曹操打出或视为打出【闪】。",
            "玛狃拉展示【杀】（spades:7）。",
            "玛狃拉发动佯攻，此【杀】为真：已被【闪】抵消，计入使用次数。",
        ])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        kill = self.give(engine, "P1", "sha")[0]
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=kill)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), self.action_ids(engine)),
                         (3, ["tao", "sha"], []))
        self.told(engine, mark, "展示【杀】", "发动佯攻，使用【杀】", "1点杀伤害，体力降至3")

    def test_the_button_is_offered_for_each_seat_in_reach_once_a_play_phase(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.assertEqual(self.action_ids(engine), ["skill:yanggong:AI1", "skill:yanggong:AI3"])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.assertEqual(self.action_ids(engine), [])                  # no card to declare
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.give(engine, "AI1", "tao")
        self.acted(engine, "play:kill", Router())                      # the 杀 of the phase is used already
        self.assertEqual(self.action_ids(engine), [])


class YapoTests(SkillCase):
    """压迫: whenever another player recovers, it drops a card of its areas for each point; the hero's own recovery
    and a player without cards are left alone."""

    def test_when_another_player_recovers_it_drops_a_card_for_each_point(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao", "tao", "tao")
        engine._player("AI1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"ask:yapo:discard": FIRST})
        self.drive(engine, engine.heal("AI1", 2), route)
        self.assertEqual(self.asked(route), [("AI1", "ask:yapo:discard")] * 2)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (4, ["tao"]))
        self.assertEqual(self.lines(engine, mark), ["曹操回复2点体力，当前4/4。",
                                                    "玛狃拉发动压迫，曹操弃置【桃】（hearts:3）。",
                                                    "曹操弃置：【桃】。",           # the discard is public (2026-12-13)
                                                    "玛狃拉发动压迫，曹操弃置【桃】（hearts:4）。",
                                                    "曹操弃置：【桃】。"])

    def test_a_peach_used_in_its_own_turn_makes_its_user_drop_a_card_and_equipment_counts(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao", "tao")
        axe = self.equip(engine, "AI1", "axe")[0]
        engine._player("AI1").hp = 2
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:yapo:discard": lambda request: option(request, value=axe)})
        self.acted(engine, "play:tao", route, seat="AI1")
        self.assertEqual(self.asked(route), [("AI1", "ask:yapo:discard")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1"), self.kinds(engine, "AI1", equipment=True)),
                         (3, ["tao"], ["tao"]))
        self.assertEqual(self.lines(engine, mark), ["曹操使用【桃】。", "曹操回复1点体力，当前3/4。",
                                                    "玛狃拉发动压迫，曹操弃置【贯石斧】（diamonds:5）。",
                                                    "曹操弃置：【贯石斧】。"])            # the discard is public (2026-12-13)

    def test_the_heros_own_recovery_and_a_player_without_cards_are_left_alone(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        route = Router()
        self.drive(engine, engine.heal("P1", 1), route)
        self.assertEqual((self.asked(route), self.kinds(engine, "P1")), ([], ["tao"]))
        self.clear_hand(engine)
        engine._player("AI1").hp = 2
        self.drive(engine, engine.heal("AI1", 1), route)
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([], 3))
