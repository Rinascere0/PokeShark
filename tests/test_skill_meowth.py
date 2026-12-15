"""The skills of 喵喵 (meowth): 拾荒 and 聚宝."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase

from tests.skill_case import FIRST, PASS, SEATS, YES, Router, SkillCase, option

DUEL = ("meowth", "caocao")


class ShihuangTests(SkillCase):
    def test_an_equipment_another_player_replaces_is_taken_on_a_black_judgement(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        crossbow, = self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "axe")
        judge, = self.top(engine, "sha", suit="spades")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"shihuang": YES})
        self.acted(engine, "equip:", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "shihuang")])
        self.assertEqual(self.zone(engine, crossbow), "P1.hand")
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "crossbow"])
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["axe"])
        self.assertEqual(self.zone(engine, judge), "discard_pile")
        self.told(engine, mark, "曹操使用【贯石斧】", "喵喵进行拾荒判定，翻开【杀】（spades:7）",
                  "喵喵发动拾荒，判定为黑色，获得此牌", "曹操装备【贯石斧】")

    def test_a_red_judgement_leaves_the_card_and_the_judgement_card_to_the_discard_pile(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        crossbow, = self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "axe")
        judge, = self.top(engine, "tao")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "equip:", Router({"shihuang": YES}), seat="AI1")
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual((self.zone(engine, crossbow), self.zone(engine, judge)), ("discard_pile", "discard_pile"))
        self.told(engine, mark, "喵喵进行拾荒判定，翻开【桃】", "曹操装备【贯石斧】")
        self.assertEqual(self.said(engine, "发动拾荒"), 0)

    def test_nothing_happens_when_it_says_no(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        crossbow, = self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "axe")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"shihuang": PASS})
        self.acted(engine, "equip:", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "shihuang")])
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.assertEqual(self.lines(engine, mark), ["曹操使用【贯石斧】。", "曹操装备【贯石斧】。"])

    def test_it_is_asked_of_nothing_in_its_own_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "axe")
        self.give(engine, "AI1", "tao")
        route = Router({"shihuang": YES})
        self.acted(engine, "equip:", route)                       # its own card, its own turn
        self.assertNotIn(("P1", "shihuang"), self.asked(route))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", "tao")
        self.equip(engine, "AI1", "crossbow")
        mark = len(self.texts(engine))
        route = Router({"shihuang": YES, "dismantle_area": "equipment"})
        self.acted(engine, "play:dismantle", route)               # another's card, still its own turn
        self.assertEqual(self.asked(route), [("P1", "dismantle_area")])
        self.told(engine, mark, "过河拆桥弃置曹操的【诸葛连弩】")

    def test_its_own_equipment_lost_to_another_players_card_is_not_asked_of(self) -> None:
        engine = self.scene(("caocao", "meowth"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", "tao")
        crossbow, = self.equip(engine, "AI1", "crossbow")
        mark = len(self.texts(engine))
        route = Router({"shihuang": YES, "dismantle_area": "equipment"})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual(self.asked(route), [("P1", "dismantle_area")])
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.told(engine, mark, "过河拆桥弃置喵喵的【诸葛连弩】")

    def test_an_equipment_a_card_makes_a_third_player_lose_is_heard(self) -> None:
        engine = self.scene(("caocao", "meowth", "guanyu", "zhangfei", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", "tao")
        crossbow, = self.equip(engine, "AI3", "crossbow")
        judge, = self.top(engine, "sha", suit="clubs")
        mark = len(self.texts(engine))
        route = Router({"shihuang": YES, "dismantle_area": "equipment"})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual(self.asked(route), [("P1", "dismantle_area"), ("AI1", "shihuang")])
        self.assertEqual((self.zone(engine, crossbow), self.zone(engine, judge)), ("AI1.hand", "discard_pile"))
        self.told(engine, mark, "喵喵发动拾荒，判定为黑色，获得此牌", "过河拆桥弃置张飞的【诸葛连弩】")


class JubaoTests(SkillCase):
    def test_a_hand_card_is_taken_from_every_player_with_more_vigour_and_from_nobody_else(self) -> None:
        engine = self.scene(("meowth", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow")
        for seat in SEATS[1:]:
            self.give(engine, seat, "shan")
        engine._player("AI1").hp = 3                              # as much vigour as the hero: not richer
        engine._player("AI2").hp = 3
        mark = len(self.texts(engine))
        route = Router({"jubao": YES, "jubao:who": lambda request: tuple(o.choice_id for o in request.options if o.choice_id != "pass")})
        self.acted(engine, "equip:", route)
        self.assertEqual([kind for _, kind in self.asked(route)], ["jubao", "jubao:who"])
        self.assertEqual([self.hand_count(engine, seat) for seat in SEATS], [2, 1, 1, 0, 0])
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["shan", "shan", "crossbow"])
        self.assertFalse([line for line in self.lines(engine, mark) if "聚宝" in line])

    def test_a_hand_over_the_most_vigour_turns_the_card_over_and_ends_the_turn_at_once(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "tao", "tao", "tao")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        self.acted(engine, "equip:", Router({"jubao": YES, "jubao:who": FIRST}))
        self.told(engine, mark, "喵喵发动聚宝，手牌数（4）超过体力上限，将武将牌翻面并立即结束回合", "喵喵的武将牌翻面",
                  "喵喵的回合立即结束", "喵喵的武将牌翻回正面，跳过这个回合")
        self.assertEqual(engine.state.turn_number, 6)             # its next turn was skipped; it is its turn again
        self.assertFalse(engine.is_turned_over("P1"))
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "tao", "tao", "shan", "shan", "shan"])

    def test_nothing_is_taken_when_it_says_no_and_nobody_is_asked_where_nobody_is_richer(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "tao")
        self.give(engine, "AI1", "shan", "shan", "shan")
        route = Router({"jubao": PASS})
        self.acted(engine, "equip:", route)
        self.assertEqual(self.asked(route), [("P1", "jubao")])
        self.assertEqual((self.hand_count(engine, "P1"), self.hand_count(engine, "AI1")), (1, 3))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "tao")
        engine._player("AI1").hp = 3
        self.give(engine, "AI1", "shan", "shan", "shan")
        route = Router({"jubao": YES})
        self.acted(engine, "equip:", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual((self.hand_count(engine, "P1"), self.hand_count(engine, "AI1")), (1, 3))

    def test_an_equipment_used_outside_its_own_play_phase_is_not_asked_of(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", "tao")
        self.give(engine, "AI1", "shan", "shan", "shan")
        self.it_is_the_turn_of(engine, "AI1")
        engine.state.phase = GamePhase.DISCARD
        mark = len(self.texts(engine))
        route = Router({"jubao": YES})
        self.drive(engine, engine._equip_card("P1", self.cards(engine, "P1")[0]), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), ["喵喵装备【诸葛连弩】。"])
