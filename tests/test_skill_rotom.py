"""The skills of 洛托姆 (rotom): 戏法 and 鬼火."""

from __future__ import annotations

from pokeshark.engine.gameplay import GameEngine

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class XifaTests(SkillCase):
    def test_the_cards_of_one_slot_are_swapped_and_the_skill_is_spent_for_the_play_phase(self) -> None:
        engine = self.scene(("rotom", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.equip(engine, "P1", "renwang_shield")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "duel")
        self.equip(engine, "AI1", "bagua_formation")
        mark = len(self.texts(engine))
        route = Router({"xifa:choose": "swap", "xifa:slot": FIRST})
        self.acted(engine, "skill:xifa", route)
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["tao", "shan", "bagua_formation"])
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["tao", "duel", "renwang_shield"])
        self.assertEqual(self.asked(route), [("P1", "xifa:choose"), ("P1", "xifa:slot")])
        self.told(engine, mark, "洛托姆发动戏法，与关羽交换防具位置的牌。")
        # once a play phase
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])

    def test_swapping_a_slot_the_hero_has_nothing_in_costs_it_a_hand_card(self) -> None:
        engine = self.scene(("rotom", "guanyu"))
        self.clear_hand(engine)
        tao, _ = self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "duel")
        self.equip(engine, "AI1", "crossbow")
        mark = len(self.texts(engine))
        route = Router({"xifa:choose": "swap", "xifa:slot": FIRST,
                        "xifa:give": lambda request: option(request, value=tao)})
        self.acted(engine, "skill:xifa", route)
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["shan", "crossbow"])
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["tao", "duel", "tao"])
        self.assertEqual(self.asked(route), [("P1", "xifa:choose"), ("P1", "xifa:slot"), ("P1", "xifa:give")])
        self.told(engine, mark, "洛托姆发动戏法，与关羽交换武器位置的牌。", "洛托姆发动戏法，交给关羽一张手牌。")

    def test_trading_hands_takes_one_card_and_gives_one(self) -> None:
        engine = self.scene(("rotom", "guanyu"))
        self.clear_hand(engine)
        _, shan = self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel")
        mark = len(self.texts(engine))
        route = Router({"xifa:choose": "trade", "xifa:give": lambda request: option(request, value=shan)})
        self.acted(engine, "skill:xifa", route)
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "duel"])
        self.assertEqual(self.kinds(engine, "AI1"), ["shan"])
        self.assertEqual(self.asked(route), [("P1", "xifa:choose"), ("P1", "xifa:give")])
        self.told(engine, mark, "洛托姆发动戏法，获得关羽一张手牌，然后交给其一张手牌。")


class GuihuoTests(SkillCase):
    def ghost_fire(self, suit: str) -> tuple[GameEngine, Router]:
        """洛托姆 ends its turn with 鬼火: a card of ``suit`` is discarded, and the judgement turns up a spade 决斗."""
        engine = self.scene(("rotom", "guanyu"))
        self.clear_hand(engine)
        cost = self.give(engine, "P1", "sha" if suit == "spades" else "tao", suit=suit)[0]
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.top(engine, "duel", suit="spades")
        route = Router({"guihuo": YES, "guihuo:cost": lambda request: option(request, value=cost),
                        "guihuo:target": lambda request: option(request, value="AI1")})
        self.fired(engine, "turn_ended", "P1", route)
        return engine, route

    def test_the_same_suit_names_a_player_whose_damage_is_less_by_one_until_the_next_turn_starts(self) -> None:
        engine, route = self.ghost_fire("spades")
        self.assertEqual(self.asked(route), [("P1", "guihuo"), ("P1", "guihuo:cost"), ("P1", "guihuo:target")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(engine.flag("AI1", "guihuo"), ("P1", 3))
        self.told(engine, 0, "洛托姆发动鬼火，弃置【杀】。", "洛托姆进行鬼火判定，翻开【决斗】（spades:A）。",
                  "洛托姆发动鬼火，令关羽在你下个回合开始前首次造成的非火焰伤害-1。")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router())                       # the first damage is less by one
        self.harm(engine, "AI1", "P1", 1, Router())                       # the ghost fire is spent: this one comes whole
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.told(engine, mark, "洛托姆受到关羽造成的1点技能伤害，体力降至2。", "洛托姆受到关羽造成的1点技能伤害，体力降至1。")

    def test_fire_damage_is_not_less_and_it_ends_when_the_next_turn_starts(self) -> None:
        engine, _ = self.ghost_fire("spades")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router(), nature="fire")
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.told(engine, mark, "洛托姆受到关羽造成的1点火属性技能伤害，体力降至2。")
        self.fired(engine, "turn_started", "P1", Router())
        self.assertIsNone(engine.flag("AI1", "guihuo"))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.told(engine, mark, "洛托姆受到关羽造成的1点技能伤害，体力降至1。")

    def test_another_suit_gives_the_hero_the_judgement_card_and_saying_no_gives_nothing(self) -> None:
        engine = self.scene(("rotom", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        route = Router({"guihuo": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "guihuo")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan"])
        self.assertEqual(self.said(engine, "发动鬼火"), 0)
        engine, route = self.ghost_fire("hearts")
        self.assertIsNone(engine.flag("AI1", "guihuo"))
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "duel"])       # the judgement card, for the 桃 discarded
        self.assertEqual(self.asked(route)[1:], [("P1", "guihuo:cost")])
        self.told(engine, 0, "洛托姆发动鬼火，弃置【桃】。", "洛托姆进行鬼火判定，翻开【决斗】（spades:A）。",
                  "洛托姆发动鬼火，获得判定牌【决斗】（spades:A）。")
