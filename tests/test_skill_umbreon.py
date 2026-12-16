"""The skills of 月精灵 (umbreon): 欺诈 and 夜息."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

HEROES = ("umbreon", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 月精灵 with 曹操 next to it (the others ask nothing of their own)."""


class QizhaTests(SkillCase):
    """欺诈: where the hero's 杀 names its target the hero may take the target's weapon's effect for that one
    杀; where the target reaches further or holds more cards the hero may instead raise that 杀 by one."""

    def test_the_targets_axe_may_be_used_to_make_a_dodged_kill_hit(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "tao")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "axe")
        mark = len(self.texts(engine))
        route = Router({"qizha": "lend", "flash": lambda request: option(request, value=shan),
                        "axe_payment": lambda request: tuple(item.choice_id for item in request.options
                                                             if item.category == "discard")[:2]})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [
            ("P1", "qizha"), ("AI1", "flash"), ("P1", "axe_payment"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, []))    # the two cards were paid
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["axe"])              # and the axe stays 曹操's
        self.assertEqual(self.lines(engine, mark), [
            "月精灵使用【杀】。",
            "月精灵发动欺诈，额外发动【贯石斧】的效果。",
            "【杀】已锁定曹操为实际目标。",          # said once the skills that act where a 杀 names its target have acted
            "曹操打出或视为打出【闪】。",
            "贯石斧同时弃置两张牌：【桃】、【桃】；原杀不重新检查距离。",   # the discards are named (2026-12-13)
            "曹操受到月精灵造成的1点贯石斧伤害，体力降至3。",
        ])

    def test_a_target_that_reaches_further_or_holds_more_may_be_raised_instead(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "tao")                       # one more card than the hero: the raise is offered
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"qizha": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)                  # one more than one: the 杀 came in raised
        self.told(engine, mark, "月精灵发动欺诈，此杀对曹操伤害+1。")
        engine = self.scene(HEROES)                                   # where both are offered the hero chooses: the axe
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "tao")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "axe")
        mark = len(self.texts(engine))
        route = Router({"qizha": "raise", "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 4)                  # the dodge stood: the raise rides on the damage
        self.told(engine, mark, "月精灵发动欺诈，此杀对曹操伤害+1。")

    def test_it_is_not_offered_on_a_decline_or_where_there_is_no_other_weapon(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "axe")
        route = Router({"qizha": PASS, "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "qizha"), ("AI1", "flash")])        # no axe to pay: dodged
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (4, ["tao"]))
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")                         # the 杀 is out of the hand while it is resolved
        self.give(engine, "AI1", "tao")
        route = Router({"qizha": YES})
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("P1", "qizha"), self.asked(route))                            # no weapon, as many cards: nothing offered
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "axe")
        self.equip(engine, "P1", "axe")
        route = Router({"qizha": YES})
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("P1", "qizha"), self.asked(route))                            # the same weapon, and neither reaches further
        self.assertEqual(self.said(engine, "欺诈"), 0)

    def test_the_targets_qinggang_sword_makes_the_kill_ignore_the_armour(self) -> None:
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "bagua_formation", "qinggang_sword")
        mark = len(self.texts(engine))
        route = Router({"qizha": "lend", "flash": lambda request: option(request, value=shan)})   # the sword reaches further: a three-way ask
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "qizha"), ("AI1", "flash")])
        flash = next(request for request in route.asked if request.kind == "flash")
        self.assertEqual([item.choice_id for item in flash.options], ["pass", f"flash:{shan}"])    # no 八卦阵, and this game's lord offers no 护驾 here
        self.assertEqual(self.hp(engine, "AI1"), 4)                                     # the 闪 it played stands
        self.told(engine, mark, "发动欺诈，额外发动【青釭剑】的效果", "曹操打出或视为打出【闪】")


class YexiTests(SkillCase):
    """夜息: at the end of a turn where the hero dealt no damage it may discard a red card and heal one."""

    def test_a_quiet_turn_ends_with_a_red_card_and_one_healed(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")                                # a red card to pay
        self.harm(engine, "AI1", "P1", 1, Router())                   # damage taken is not damage dealt
        self.assertEqual(self.hp(engine, "P1"), 3)
        mark = len(self.texts(engine))
        route = Router({"yexi": YES, "yexi:pay": FIRST})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "yexi"), ("P1", "yexi:pay")])
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (4, 0))
        self.told(engine, mark, "月精灵发动夜息，弃置一张红色牌，回复1点体力。")

    def test_a_turn_where_the_hero_dealt_damage_is_not_asked(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        self.acted(engine, "play:kill", Router())                     # the hero dealt damage this turn
        mark = len(self.texts(engine))
        route = Router({"yexi": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])

    def test_no_red_card_or_whole_vigour_brings_no_ask(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")                                # a black card only
        self.harm(engine, "AI1", "P1", 1, Router())
        route = Router({"yexi": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")                                # whole vigour: nothing to heal
        route = Router({"yexi": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])
