"""The skills of 雪妖女 (froslass): 雪隐, 雹暴 and the 冰魄 it grants."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, clear_hand, harm, option, scene

HEROES = ("froslass", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 雪妖女 with 曹操 next to it (the others ask nothing of their own)."""


class XueyinTests(SkillCase):
    """雪隐: at the end of its turn the hero wears its whole hand as an armour; worn, no damage reaches it but fire,
    南蛮入侵 and 万箭齐发, and out of its turn it answers a 杀 or a 闪.  At the start of its next turn the armour is
    dropped and the hero draws as many cards as there were black ones."""

    def test_at_the_end_of_its_turn_the_hero_may_wear_its_whole_hand_as_an_armour(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = self.give(engine, "P1", "tao", "shan") + self.give(engine, "P1", "sha", suit="spades")
        mark = len(self.texts(engine))
        route = Router({"xueyin": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xueyin")])
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual(self.pile(engine, "P1", "snow"), tuple(cards))
        self.assertTrue(engine.in_state("P1", "snow"))
        self.assertEqual(self.lines(engine, mark), ["雪妖女发动雪隐，将所有手牌（3张）当一张特殊的防具牌使用。"])
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router(), kind=DamageKind.KILL)
        self.harm(engine, "AI1", "P1", 2, Router())
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (4, ["雪妖女的【雪隐】防止了这次伤害。"] * 2))     # neither a 杀 nor a plain damage
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router(), kind=DamageKind.ARROWS)
        self.harm(engine, "AI1", "P1", 1, Router(), kind=DamageKind.BARBARIANS)
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "1点万箭齐发伤害，体力降至3", "1点南蛮入侵伤害，体力降至2")
        mark = len(self.texts(engine))
        route = Router({"baobao": PASS})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")
        self.assertEqual((self.asked(route), self.hp(engine, "P1")), ([("P1", "baobao")], 1))
        self.assertEqual(self.lines(engine, mark), ["雪妖女受到曹操造成的1点火属性技能伤害，体力降至1。"])

    def test_at_the_start_of_its_next_turn_the_armour_is_dropped_and_its_black_cards_drawn(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = (self.give(engine, "P1", "sha", suit="spades") + self.give(engine, "P1", "sha", suit="clubs")
                 + self.give(engine, "P1", "tao"))
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        self.top(engine, "shan", "duel", "tao")
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.kinds(engine, "P1"), ["shan", "duel"])         # as many as there were black cards
        self.assertEqual((self.pile(engine, "P1", "snow"), engine.in_state("P1", "snow")), ((), False))
        self.assertEqual([self.zone(engine, card) for card in cards], ["discard_pile"] * 3)
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女发动雪隐，弃置此防具牌，摸等同于其中黑色牌数量的牌（2张）。",
            "雪妖女弃置：【杀】、【杀】、【桃】。",   # 每一张被弃置的牌都在战报里（2026-12-13）
            "雪妖女摸2张牌。",
        ])

    def test_out_of_its_turn_the_worn_cards_answer_a_flash_or_a_kill(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = self.give(engine, "P1", "tao", "shan", "sha")
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, value=cards[0])})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "flash")])
        self.assertEqual((self.hp(engine, "P1"), self.pile(engine, "P1", "snow"), engine.in_state("P1", "snow")),
                         (4, (), False))
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定雪妖女为实际目标。",
            "雪妖女发动雪隐，于回合外将此防具牌当【闪】使用或打出。",
            "雪妖女发动【雪隐】，以此牌当【闪】打出。",
        ])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = self.give(engine, "P1", "tao", "shan", "sha")
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        self.give(engine, "AI1", "barbarians")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"P1:duel_kill": lambda request: option(request, value=cards[0])})
        self.acted(engine, "play:barbarians", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.pile(engine, "P1", "snow")), (4, ()))
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "雪妖女发动雪隐，于回合外将此防具牌当【杀】使用或打出。",
            "雪妖女发动【雪隐】，以此牌当【杀】打出。",
            "雪妖女为南蛮入侵打出【杀】。",
        ])

    def test_declining_having_no_hand_or_wearing_already_brings_no_second_armour(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"xueyin": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([("P1", "xueyin")], []))
        self.assertEqual((self.kinds(engine, "P1"), engine.piles_of("P1")), (["tao"], ()))
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        route = Router({"xueyin": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])                              # no hand: not asked
        self.give(engine, "P1", "tao", "shan")
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        self.assertEqual(len(self.pile(engine, "P1", "snow")), 2)
        self.give(engine, "P1", "tao")
        route = Router({"xueyin": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual((self.asked(route), len(self.pile(engine, "P1", "snow"))), ([], 2))   # worn already


class BaobaoTests(SkillCase):
    """雹暴: after fire damage the hero may deal as much back to the source, and loses 雪隐 for 冰魄.  Once a game."""

    def test_after_fire_damage_the_hero_may_deal_as_much_back_and_swaps_xueyin_for_bingpo(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        route = Router({"baobao": YES})
        self.harm(engine, "AI1", "P1", 2, route, nature="fire")
        self.assertEqual(self.asked(route), [("P1", "baobao")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 2))
        self.assertEqual(engine.skills_of("P1"), ("baobao", "bingpo"))
        self.assertTrue(engine.spent("P1", "baobao"))
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女受到曹操造成的2点火属性技能伤害，体力降至2。",
            "雪妖女失去【雪隐】。",
            "雪妖女获得【冰魄】。",
            "雪妖女发动雹暴，对曹操造成2点伤害。",
            "曹操受到雪妖女造成的2点技能伤害，体力降至2。",
        ])
        route = Router({"baobao": YES})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")              # once a game
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([], 2))

    def test_a_damage_that_is_not_fire_does_not_wake_it_and_the_hero_may_decline(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        route = Router({"baobao": YES})
        self.harm(engine, "AI1", "P1", 1, route)                             # not fire: not asked
        self.assertEqual((self.asked(route), engine.skills_of("P1")), ([], ("xueyin", "baobao")))
        mark = len(self.texts(engine))
        route = Router({"baobao": PASS})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([("P1", "baobao")], 4))
        self.assertEqual(self.lines(engine, mark), ["雪妖女受到曹操造成的1点火属性技能伤害，体力降至2。"])
        engine = self.scene(HEROES)                                           # nobody's fire damage: nothing to deal
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        route = Router({"baobao": YES})
        self.harm(engine, None, "P1", 1, route, nature="fire")
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女受到无来源造成的1点火属性技能伤害，体力降至3。",
            "雪妖女失去【雪隐】。",
            "雪妖女获得【冰魄】。",
        ])


def with_bingpo():
    """A scene where 雹暴 has happened: the hero has 冰魄 and lost 雪隐."""
    engine = scene(HEROES)
    clear_hand(engine)
    harm(engine, None, "P1", 1, Router({"baobao": YES}), nature="fire")
    return engine


class BingpoTests(SkillCase):
    """冰魄 (had after 雹暴): a damage that is not fire and not less than the hero's vigour is prevented."""

    def test_a_damage_that_is_not_fire_and_not_less_than_its_vigour_is_prevented(self) -> None:
        engine = with_bingpo()
        engine._player("P1").hp = 3
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 3, Router())                           # as much as its vigour
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (3, ["雪妖女的【冰魄】防止了这次伤害。"]))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router())                          # less: dealt
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (1, ["雪妖女受到曹操造成的2点技能伤害，体力降至1。"]))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())                          # one is not less than one now
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (1, ["雪妖女的【冰魄】防止了这次伤害。"]))

    def test_fire_damage_is_not_prevented(self) -> None:
        engine = with_bingpo()
        engine._player("P1").hp = 4
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 3, route, nature="fire")              # as much as its vigour, but fire
        self.assertEqual(self.asked(route), [])                              # and nothing of the hero's is asked
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (1, ["雪妖女受到曹操造成的3点火属性技能伤害，体力降至1。"]))
