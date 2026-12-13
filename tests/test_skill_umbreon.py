"""The skills of 月精灵 (umbreon): 欺诈."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

HEROES = ("umbreon", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 月精灵 with 曹操 next to it (the others ask nothing of their own)."""


class QizhaTests(SkillCase):
    """欺诈: when the hero uses a 杀 at a player whose weapon is not the hero's own, that weapon's effect is the
    hero's too for that one 杀."""

    def test_the_targets_axe_may_be_used_to_make_a_dodged_kill_hit(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "tao")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "axe")
        mark = len(self.texts(engine))
        route = Router({"qizha": YES, "flash": lambda request: option(request, value=shan),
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
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"qizha": YES})
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("P1", "qizha"), self.asked(route))                            # no weapon to borrow
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "axe")
        self.equip(engine, "P1", "axe")
        route = Router({"qizha": YES})
        self.acted(engine, "play:kill", route)
        self.assertNotIn(("P1", "qizha"), self.asked(route))                            # the hero has the same one
        self.assertEqual(self.said(engine, "欺诈"), 0)

    def test_the_targets_qinggang_sword_makes_the_kill_ignore_the_armour(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "bagua_formation", "qinggang_sword")
        mark = len(self.texts(engine))
        route = Router({"qizha": YES, "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "qizha"), ("AI1", "flash")])
        flash = next(request for request in route.asked if request.kind == "flash")
        self.assertEqual([item.choice_id for item in flash.options], ["pass", f"flash:{shan}"])    # no 八卦阵
        self.assertEqual(self.hp(engine, "AI1"), 4)                                     # the 闪 it played stands
        self.told(engine, mark, "发动欺诈，额外发动【青釭剑】的效果", "曹操打出或视为打出【闪】")
