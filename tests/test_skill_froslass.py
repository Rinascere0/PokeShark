"""The skills of 雪妖女 (froslass): 雪隐, 雹暴 and the 冰魄 it grants."""

from __future__ import annotations

from tests.skill_case import FIRST, LEAST, PASS, YES, Router, SkillCase, clear_hand, harm, option, scene

HEROES = ("froslass", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 雪妖女 with 曹操 next to it (the others ask nothing of their own)."""


class XueyinTests(SkillCase):
    """雪隐: at the end of its turn the hero lays its whole hand over its card as 【雪】; damage that is not fire
    costs one 【雪】 and comes in one less; out of its turn a 【雪】 answers a 杀 or a 闪.  At the start of its next
    turn the black 【雪】 come to its hand and the rest are discarded."""

    def test_at_the_end_of_its_turn_the_hero_may_lay_its_whole_hand_as_snow(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = self.give(engine, "P1", "tao", "shan") + self.give(engine, "P1", "sha", suit="spades")
        mark = len(self.texts(engine))
        route = Router({"xueyin": YES})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xueyin")])
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual(self.pile(engine, "P1", "snow"), tuple(cards))
        self.assertEqual(self.lines(engine, mark), ["雪妖女发动雪隐，将全部手牌（3张）置为【雪】。"])

    def test_non_fire_damage_costs_one_snow_and_comes_in_one_less(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        mark = len(self.texts(engine))
        route = Router({"xueyin": YES})
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual((self.hp(engine, "P1"), len(self.pile(engine, "P1", "snow"))), (3, 1))
        self.assertEqual(self.asked(route), [("P1", "xueyin")])
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女发动雪隐，弃置一张【雪】，伤害-1。",
            "雪妖女弃置：【桃】。",
            "雪妖女受到曹操造成的1点技能伤害，体力降至3。",
        ])
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router({"xueyin": YES}))
        self.assertEqual(self.hp(engine, "P1"), 3)                           # one snow: one less than one is nothing
        self.told(engine, mark, "对雪妖女的伤害被抵消。")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router({"xueyin": PASS}))          # declining: the damage comes whole
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(len(self.pile(engine, "P1", "snow")), 0)            # the snow is not paid where it does nothing

    def test_at_the_start_of_its_next_turn_the_black_snow_is_gained_and_the_rest_discarded(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        cards = (self.give(engine, "P1", "sha", suit="spades") + self.give(engine, "P1", "sha", suit="clubs")
                 + self.give(engine, "P1", "tao"))
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "sha"])           # the black ones, in the hand
        self.assertEqual(self.pile(engine, "P1", "snow"), ())
        self.assertEqual([self.zone(engine, card) for card in cards], ["P1.hand", "P1.hand", "discard_pile"])
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女发动雪隐，获得2张黑色【雪】。",
            "雪妖女发动雪隐，弃置其余【雪】（1张）。",
            "雪妖女弃置：【桃】。",
        ])

    def test_out_of_its_turn_a_snow_answers_a_flash_or_a_kill(self) -> None:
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
        self.assertEqual((self.hp(engine, "P1"), self.pile(engine, "P1", "snow")), (4, tuple(cards[1:])))
        self.assertEqual(self.lines(engine, mark), [
            "曹操使用【杀】。",
            "【杀】已锁定雪妖女为实际目标。",
            "雪妖女发动雪隐，于回合外将一张【雪】当【闪】使用或打出。",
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
        self.assertEqual((self.hp(engine, "P1"), self.pile(engine, "P1", "snow")), (4, tuple(cards[1:])))
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "雪妖女发动雪隐，于回合外将一张【雪】当【杀】使用或打出。",
            "雪妖女发动【雪隐】，以此牌当【杀】打出。",
            "雪妖女为南蛮入侵打出【杀】。",
        ])

    def test_declining_having_no_hand_or_laying_already_brings_no_second_laying(self) -> None:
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
        self.assertEqual((self.asked(route), len(self.pile(engine, "P1", "snow"))), ([], 2))   # laid already


class BaobaoTests(SkillCase):
    """雹暴: after fire damage the hero may deal as much back to the source, and loses 雪隐 for 冰魄.  Once a game."""

    def test_after_fire_damage_the_hero_may_deal_as_much_back_and_swaps_xueyin_for_bingpo(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.fired(engine, "turn_ended", "P1", Router({"xueyin": YES}))
        self.assertEqual(len(self.pile(engine, "P1", "snow")), 2)
        mark = len(self.texts(engine))
        route = Router({"baobao": YES})
        self.harm(engine, "AI1", "P1", 2, route, nature="fire")
        self.assertEqual(self.asked(route), [("P1", "baobao")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 2))
        self.assertEqual(engine.skills_of("P1"), ("baobao", "bingpo"))
        self.assertTrue(engine.spent("P1", "baobao"))
        self.assertEqual(len(self.pile(engine, "P1", "snow")), 2)            # the 【雪】 stay where they lie, dead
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
    """冰魄 (had after 雹暴): once a round, damage that is not fire and not less than the hero's vigour may be
    prevented by discarding two cards."""

    def test_a_damage_not_less_than_its_vigour_may_be_prevented_by_two_cards(self) -> None:
        engine = with_bingpo()
        engine._player("P1").hp = 3
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"bingpo:pay": LEAST})                                # the two cards are the question: no 是否发动 before it
        self.harm(engine, "AI1", "P1", 3, route)                             # as much as its vigour
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (3, 0))
        self.assertEqual(self.asked(route), [("P1", "bingpo:pay")])
        request = route.asked[0]
        self.assertEqual(((request.min_choices, request.max_choices), request.options[0].choice_id, request.options[0].label),
                         ((2, 2), "pass", "不发动"))                           # exactly two, or 不发动
        self.assertEqual(self.lines(engine, mark), [
            "雪妖女发动冰魄，弃置两张牌，防止这次伤害。",
            "雪妖女弃置：【桃】、【桃】。",
        ])
        engine._player("P1").hp = 4
        mark = len(self.texts(engine))
        route = Router({"bingpo:pay": LEAST})
        self.harm(engine, "AI1", "P1", 3, route)                             # once a round: not asked again
        self.assertEqual((self.hp(engine, "P1"), self.asked(route)), (1, []))
        self.assertEqual(self.lines(engine, mark), ["雪妖女受到曹操造成的3点技能伤害，体力降至1。"])

    def test_the_round_passes_and_the_ask_comes_again(self) -> None:
        engine = with_bingpo()
        engine._player("P1").hp = 3
        self.give(engine, "P1", "tao", "tao", "tao", "tao")
        self.harm(engine, "AI1", "P1", 3, Router({"bingpo:pay": LEAST}))
        self.assertEqual(self.hp(engine, "P1"), 3)
        engine.state.round_number += 1                                       # the next round
        mark = len(self.texts(engine))
        route = Router({"bingpo:pay": LEAST})
        self.harm(engine, "AI1", "P1", 3, route)
        self.assertEqual((self.hp(engine, "P1"), self.asked(route)), (3, [("P1", "bingpo:pay")]))
        self.told(engine, mark, "雪妖女发动冰魄，弃置两张牌，防止这次伤害。")

    def test_不发动_lets_the_damage_land_and_keeps_the_round_s_use(self) -> None:
        """The cost is the question (2026-12-20): 不发动 at the two cards is the skill not used -- the damage lands, no
        card is thrown away and the round's use is not spent.  One card is not a whole answer: the engine refuses it
        before anything moves, and the request still stands."""
        engine = with_bingpo()
        engine._player("P1").hp = 3
        cards = self.give(engine, "P1", "tao", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"bingpo:pay": PASS})
        self.harm(engine, "AI1", "P1", 3, route)
        self.assertEqual((route.asked[0].kind, engine.times_used("P1", "bingpo", "round")), ("bingpo:pay", 0))
        self.assertEqual([line for line in self.lines(engine, mark) if "冰魄" in line], [])
        engine = with_bingpo()
        engine._player("P1").hp = 3
        cards = self.give(engine, "P1", "tao", "tao", "shan")
        with self.assertRaisesRegex(ValueError, "incorrect number of choices"):
            self.harm(engine, "AI1", "P1", 3, Router({"bingpo:pay": lambda request: option(request, value=cards[0])}))
        self.assertEqual((self.hand_count(engine, "P1"), engine.pending_request.kind), (3, "bingpo:pay"))

    def test_fire_damage_and_a_smaller_one_are_not_asked(self) -> None:
        engine = with_bingpo()
        engine._player("P1").hp = 4
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 3, route, nature="fire")              # as much as its vigour, but fire
        self.assertEqual(self.asked(route), [])                              # and nothing of the hero's is asked
        self.assertEqual((self.hp(engine, "P1"), self.lines(engine, mark)),
                         (1, ["雪妖女受到曹操造成的3点火属性技能伤害，体力降至1。"]))
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"bingpo:pay": FIRST})
        self.harm(engine, "AI1", "P1", 1, route)                             # less than its vigour now: not asked
        self.assertEqual((self.hp(engine, "P1"), self.asked(route), self.lines(engine, mark)),
                         (1, [], ["雪妖女受到曹操造成的1点技能伤害，体力降至1。"]))
        self.assertEqual(self.hand_count(engine, "P1"), 2)                   # and nothing was thrown away
