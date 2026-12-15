"""The skills of 阿勃梭鲁 (absol): 灾厄."""

from __future__ import annotations

from pokeshark.engine.state import Visibility

from tests.skill_case import PASS, YES, Router, SkillCase, option

HEROES = ("absol", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 阿勃梭鲁 with 曹操 next to it (the others ask nothing of their own)."""


class ZaiETests(SkillCase):
    """灾厄: a damage the hero deals lets it lay a hand card face down over the target's card as a 【厄】 (three at
    most), drawing one where the target had none.  At the carrier's preparation it may discard a hand card to flip
    the top one and keeps it where the suits agree; after that three or more cost three vigour and, the carrier
    living, are all taken."""

    def test_a_damage_the_hero_deals_lets_it_lay_a_hand_card_face_down_over_the_target(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        doom = self.give(engine, "P1", "tao", suit="hearts")[0]
        self.give(engine, "AI1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"zai_e": YES, "zai_e:card": lambda request: option(request, value=doom), "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "zai_e"), ("P1", "zai_e:card"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.pile(engine, "AI1", "doom"), (doom,))
        self.assertEqual(engine.state.cards[doom].visibility, Visibility.OWNER_ONLY)     # the hero's eyes only
        self.assertEqual(engine.state.cards[doom].owner_id, "P1")
        self.assertEqual(self.hand_count(engine, "P1"), 1)                               # the first 厄 draws one
        self.told(engine, mark, "造成的1点杀伤害", "发动灾厄，将一张手牌背面置于曹操处，称为【厄】",
                  "阿勃梭鲁发动灾厄，其此前没有【厄】，摸一张牌。", "阿勃梭鲁摸1张牌。")

    def test_no_lay_for_a_refusal_or_an_empty_hand_or_a_full_three(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"zai_e": PASS, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "zai_e"), ("AI1", "jianxiong")])
        self.assertEqual(engine.piles_of("AI1"), ())
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")                     # the 杀 was the hero's last card
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"zai_e": YES, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong")])      # nothing to lay: not asked
        self.assertEqual(engine.piles_of("AI1"), ())
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        dooms = self.give(engine, "P1", "tao", "shan", "sha")
        self.drive(engine, engine.to_pile("AI1", "doom", dooms, face_down=True), Router())
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"zai_e": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if "zai_e" in kind], [])   # three already: not asked
        self.assertEqual(len(self.pile(engine, "AI1", "doom")), 3)

    def test_declining_or_having_no_card_left_lays_nothing(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"zai_e": PASS, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "zai_e"), ("AI1", "jianxiong")])
        self.assertEqual(engine.piles_of("AI1"), ())
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")                     # the 杀 was the hero's last card
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"zai_e": YES, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong")])      # nothing to lay: not asked
        self.assertEqual(engine.piles_of("AI1"), ())

    def test_at_the_carriers_turn_start_cards_are_flipped_while_the_suits_agree(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        under = self.give(engine, "P1", "tao", suit="hearts")[0]         # laid first: it lies under
        top = self.give(engine, "P1", "sha", suit="spades")[0]
        same = self.give(engine, "AI1", "sha", suit="spades")[0]
        other = self.give(engine, "AI1", "tao", suit="diamonds")[0]
        for card in (under, top):
            self.drive(engine, engine.to_pile("AI1", "doom", card, face_down=True), Router())
        mark = len(self.texts(engine))

        def cost(request):                                  # the card of the suit of the top 【厄】 where there is one
            return option(request, value=same) or option(request, value=other)

        route = Router({"ask:zai_e": YES, "ask:zai_e:cost": cost})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [
            ("AI1", "ask:zai_e"), ("AI1", "ask:zai_e:cost"), ("AI1", "ask:zai_e"), ("AI1", "ask:zai_e:cost")])
        self.assertEqual(self.cards(engine, "AI1"), [top])              # kept the one whose suit agreed
        self.assertEqual(self.pile(engine, "AI1", "doom"), (under,))    # the other stays, flipped for all to see
        self.assertEqual(engine.state.cards[under].visibility, Visibility.PUBLIC)
        self.assertEqual(self.lines(engine, mark), [
            "曹操弃置：【杀】。",                     # a discarded card is public: whose which card it was (2026-12-13)
            "阿勃梭鲁发动灾厄，曹操翻开【杀】（spades:7），弃置【杀】（spades:8）：花色相同。",
            "曹操弃置：【桃】。",
            "阿勃梭鲁发动灾厄，曹操翻开【桃】（hearts:3），弃置【桃】（diamonds:Q）：花色不同。",
        ])
        route = Router({"ask:zai_e": PASS})
        self.fired(engine, "turn_started", "AI1", route)                # what is left may be left alone
        self.assertEqual(self.asked(route), [("AI1", "ask:zai_e")])
        self.assertEqual(self.pile(engine, "AI1", "doom"), (under,))

    def test_with_three_cards_left_the_carrier_loses_three_vigour_and_takes_them_all(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        dooms = self.give(engine, "P1", "tao", "shan", "sha")
        for card in dooms:
            self.drive(engine, engine.to_pile("AI1", "doom", card, face_down=True), Router())
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"ask:zai_e": PASS})
        self.fired(engine, "turn_started", "AI1", route)                 # left alone, the reckoning follows
        self.assertEqual(self.asked(route), [("AI1", "ask:zai_e")])
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.kinds(engine, "AI1"), ["tao", "tao", "shan", "sha"])
        self.assertEqual([engine.state.cards[card].visibility for card in dooms], [Visibility.OWNER_ONLY] * 3)
        self.assertEqual(self.pile(engine, "AI1", "doom"), ())
        self.told(engine, mark, "阿勃梭鲁发动灾厄，曹操仍有三张【厄】：失去3点体力。", "曹操失去3点体力（当前1）",
                  "阿勃梭鲁发动灾厄，曹操存活，获得全部【厄】")
