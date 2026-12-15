"""The skills of 美洛耶塔 (meloetta): 舞步, the card its toggle side converts, and 节拍's extra settlement."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("meloetta", "caocao")


class WubuTests(SkillCase):
    def test_on_yang_a_non_basic_card_is_used_as_a_kill_and_the_side_switches(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "dismantle")
        mark = len(self.texts(engine))
        route = Router({})
        self.assertTrue(self.play(engine, "play:kill:card:clubs_2_EX_1", route))
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertIn("美洛耶塔发动舞步，使用【杀】。", self.lines(engine, mark))
        self.assertIn("美洛耶塔发动舞步，舞步转为阴。", self.lines(engine, mark))
        self.assertFalse(self.play(engine, "play:kill:card:clubs_2_EX_1", route))   # yin: no conversion of a non-basic

    def test_on_yin_a_basic_card_is_used_as_a_duel(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "dismantle")
        self.play(engine, "play:kill:card:clubs_2_EX_1", Router({}))               # yang spent, the side is yin
        self.give(engine, "P1", "shan")
        acts = [a.action_id for a in engine.available_actions("P1") if "duel" in a.action_id]
        self.assertTrue(any(action.startswith("play:duel:card:") for action in acts))
        route = Router({"AI1:duel_kill": "pass"})
        self.assertTrue(self.play(engine, acts[0], route))
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 2))
        self.assertIn("美洛耶塔发动舞步，使用【决斗】。", self.texts(engine))
        self.assertIn("美洛耶塔发动舞步，舞步转为阳。", self.texts(engine))


class JiepaiTests(SkillCase):
    def test_a_second_kill_settles_once_more_against_one_target(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"jiepai": "yes", "jiepai:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong"), ("AI1", "flash"),
                                             ("AI1", "jianxiong"), ("P1", "jiepai"), ("P1", "jiepai:target"),
                                             ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.lines(engine, mark)[-4:], [
            "美洛耶塔发动节拍，节拍：对曹操额外结算一次。",
            "【杀】对曹操额外结算一次。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到美洛耶塔造成的1点杀伤害，体力降至1。",
        ])

    def test_a_second_trick_settles_once_more(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "steal", "steal")
        self.give(engine, "AI1", "tao", "shan", "negate")
        route = Router({"jiepai": "yes", "jiepai:target": "first"})
        self.assertTrue(self.play(engine, "play:steal", route))
        acts = [a.action_id for a in engine.available_actions("P1") if a.action_id.startswith("play:steal")]
        self.assertTrue(self.play(engine, acts[0], route))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["negate", "shan", "tao"], []))
        self.assertIn("【顺手牵羊】对曹操额外结算一次。", self.texts(engine))

    def test_where_the_skill_is_declined_the_card_settles_once_alone(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha")
        route = Router({"jiepai": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "jiepai"), 1)
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_it_is_asked_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha", "sha")
        route = Router({"jiepai": "yes", "jiepai:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "jiepai"), 1)

    def test_a_peach_as_the_second_basic_brings_no_settlement(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha")
        self.harm(engine, "AI1", "P1", 1)                     # wounded: the 桃 may be used
        self.give(engine, "P1", "tao")
        route = Router({"jiepai": "yes"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "tao"][0]
        self.drive(engine, engine.use_card("P1", card_id), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "jiepai"), 0)
