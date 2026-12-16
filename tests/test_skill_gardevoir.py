"""The skills of 沙奈朵 (gardevoir): 特攻 and 高音."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

HEROES = ("gardevoir", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 沙奈朵 with 曹操 next to it (the others ask nothing of their own)."""


class TegongTests(SkillCase):
    """特攻: when the hero's 杀 names a player with hand cards, the hero may have one of them shown: of the 杀's
    suit the 杀 cannot be dodged; of another suit the card is discarded."""

    def test_a_shown_card_of_the_kills_suit_makes_the_kill_unanswerable_and_stays_the_targets(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        kill = self.give(engine, "P1", "sha", suit="hearts")[0]
        shan = self.give(engine, "AI1", "shan", suit="hearts")[0]
        self.give(engine, "AI1", "tao", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"tegong": YES, "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "tegong"), ("AI1", "jianxiong")])    # its 闪 is not asked for
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual((self.kinds(engine, "AI1"), self.zone(engine, shan)), (["tao", "shan"], "AI1.hand"))
        self.assertEqual(engine.flag("P1", "tegong"), kill)                 # kept for this 杀 alone
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "曹操展示【闪】（hearts:2）。",
            "沙奈朵发动特攻，展示的牌与此杀花色相同，其不可用【闪】响应。",
            "【杀】已锁定曹操为实际目标。",          # said once the skills that act where a 杀 names its target have acted
            "曹操受到沙奈朵造成的1点杀伤害，体力降至3。",
        ])

    def test_a_shown_card_of_another_suit_is_discarded(self) -> None:
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({"tegong": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "tegong"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, []))   # shown, dropped, hit; the 闪 the show discarded is never asked for
        self.assertEqual(self.zone(engine, shan), "discard_pile")
        self.assertIsNone(engine.flag("P1", "tegong"))
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "曹操展示【闪】（hearts:2）。",
            "沙奈朵发动特攻，展示的牌与此杀花色不同，弃置该牌。",
            "曹操弃置：【闪】。",                    # a discarded card is public: whose which card it was (2026-12-13)
            "【杀】已锁定曹操为实际目标。",          # said once the skills that act where a 杀 names its target have acted
            "曹操受到沙奈朵造成的1点杀伤害，体力降至3。",
        ])

    def test_declining_leaves_the_kill_answerable_and_no_hand_card_or_no_kill_brings_no_prompt(self) -> None:
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({"tegong": PASS, "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "tegong"), ("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "tegong")), (4, None))
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操打出或视为打出【闪】。",
        ])
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router({"tegong": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # no card to show: not asked
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.give(engine, "AI1", "tao")
        route = Router({"tegong": YES, "duel_kill": PASS})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])         # a 决斗 is no 杀


    def test_once_a_turn_and_the_next_turn_asks_again(self) -> None:
        engine = self.scene(("gardevoir", "caocao"))
        self.clear_hand(engine)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "crossbow")
        self.acted(engine, "equip:crossbow", Router({}))
        self.give(engine, "P1", "sha", "sha", "sha", "sha")
        self.give(engine, "AI1", "tao", "tao")
        engine.gain_armour("AI1", 5)                                       # the four kills hit armour, not vigour
        def asked_of(route):
            return [(r.player_id, r.kind) for r in route.asked if r.kind == "tegong"]

        route = Router({"tegong": PASS})
        self.acted(engine, "play:kill", route)                              # declined: nothing is spent
        self.assertEqual(asked_of(route), [("P1", "tegong")])
        self.acted(engine, "play:kill", route)
        self.assertEqual(asked_of(route), [("P1", "tegong"), ("P1", "tegong")])     # a decline spends nothing
        route = Router({"tegong": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(asked_of(route), [("P1", "tegong")])
        route = Router({})
        self.acted(engine, "play:kill", route)
        self.assertEqual(asked_of(route), [])                               # once a turn
        self.finish_turn(engine, Router())                                  # through 曹操's turn to the hero's next
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"tegong": YES})
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", route)
        self.assertEqual(asked_of(route), [("P1", "tegong")])               # the next turn asks again
        self.told(engine, mark, "沙奈朵发动特攻，展示的牌与此杀花色不同，弃置该牌。")


class GaoyinTests(SkillCase):
    """高音: the hero's 杀 at a player with an armour in its equipment deals one more; a horse is no armour, and a
    marked armour does nothing."""

    def test_a_kill_at_a_seat_with_an_armour_deals_one_more(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "bagua_formation")
        mark = len(self.texts(engine))
        route = Router({"tegong": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "tegong"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到沙奈朵造成的2点杀伤害，体力降至2。",
        ])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "chitu")                                 # a horse is not an armour
        mark = len(self.texts(engine))
        route = Router({"tegong": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到沙奈朵造成的1点杀伤害，体力降至3。",
        ])

    def test_the_heros_own_qinggang_blade_leaves_the_armour_ineffective(self) -> None:
        engine = self.scene(HEROES, seed=20261210)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "P1", "qinggang_sword")                          # the armour does nothing against this 杀
        self.equip(engine, "AI1", "bagua_formation")
        mark = len(self.texts(engine))
        route = Router({"tegong": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual([r.kind for r in route.asked], ["tegong", "jianxiong"])   # no 八卦阵 judgement: the sword ignores it
        self.assertEqual(self.hp(engine, "AI1"), 3)                         # no armour, no more damage
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到沙奈朵造成的1点杀伤害，体力降至3。",
        ])

    def test_another_players_kill_the_heros_own_damage_and_a_marked_armour_are_left_alone(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        kill = self.give(engine, "AI1", "sha")[0]
        self.equip(engine, "P1", "bagua_formation")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual((self.asked(route), self.hp(engine, "P1")), ([("P1", "flash")], 2))
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定沙奈朵为实际目标。",
            "沙奈朵受到曹操造成的1点杀伤害，体力降至2。",
        ])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.equip(engine, "AI1", "bagua_formation")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router())                         # not a 杀
        self.assertEqual(self.lines(engine, mark), ["曹操受到沙奈朵造成的1点技能伤害，体力降至3。"])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        bagua = self.equip(engine, "AI1", "bagua_formation")[0]
        engine.cut("AI1", bagua)                                             # marked 切裂, as 利刃 marks one
        mark = len(self.texts(engine))
        route = Router({"tegong": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到沙奈朵造成的1点杀伤害，体力降至3。",
        ])
