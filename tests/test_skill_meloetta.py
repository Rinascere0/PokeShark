"""The skills of 美洛耶塔 (meloetta): 舞步, the card its toggle side converts, and 节拍's extra settlement."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase

DUEL = ("meloetta", "caocao")


class WubuTests(SkillCase):
    def test_on_yang_a_non_basic_card_is_used_as_a_kill_and_the_side_switches(self) -> None:
        engine = self.scene(DUEL)
        (dismantle_id,) = self.give(engine, "P1", "dismantle")
        mark = len(self.texts(engine))
        route = Router({})
        self.assertTrue(self.play(engine, f"skill:wubu:sha:{dismantle_id}", route))
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertIn("美洛耶塔发动舞步，使用【杀】。", self.lines(engine, mark))
        self.assertIn("美洛耶塔发动舞步，舞步转为阴。", self.lines(engine, mark))
        self.assertFalse(self.play(engine, f"skill:wubu:sha:{dismantle_id}", route))   # yin: no conversion of a non-basic

    def test_on_yin_a_basic_card_is_used_as_a_duel(self) -> None:
        engine = self.scene(DUEL)
        (dismantle_id,) = self.give(engine, "P1", "dismantle")
        self.play(engine, f"skill:wubu:sha:{dismantle_id}", Router({}))            # yang spent, the side is yin
        self.give(engine, "P1", "shan")
        acts = [a.action_id for a in engine.available_actions("P1") if "duel" in a.action_id]
        self.assertTrue(any(action.startswith("skill:wubu:duel:") for action in acts))
        route = Router({"AI1:duel_kill": "pass"})
        self.assertTrue(self.play(engine, acts[0], route))
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 2))
        self.assertIn("美洛耶塔发动舞步，使用【决斗】。", self.texts(engine))
        self.assertIn("美洛耶塔发动舞步，舞步转为阳。", self.texts(engine))

    def test_on_yang_a_non_basic_card_is_also_the_drink(self) -> None:
        # PENDING 135 (2027-01-01): the 军争篇 brought the drink, so the draft's own reading stands again
        engine = self.scene(DUEL)
        (harvest_id,) = self.give(engine, "P1", "harvest")
        acts = [a.action_id for a in engine.available_actions("P1") if a.intent.card_id == harvest_id]
        self.assertIn(f"skill:wubu:jiu:{harvest_id}", acts)
        self.assertIn(f"skill:wubu:sha:{harvest_id}:AI1", acts)
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, f"skill:wubu:jiu:{harvest_id}", Router({})))
        self.assertEqual(self.lines(engine, mark),
                         ["美洛耶塔发动舞步，使用【酒】。", "美洛耶塔发动舞步，舞步转为阴。",
                          "美洛耶塔使用【酒】，本回合下一张【杀】伤害+1。"])

    def test_the_drink_the_side_deemed_wakes_for_the_next_blow(self) -> None:
        engine = self.scene(DUEL)
        harvest_id, sha_id = self.give(engine, "P1", "harvest", "sha")
        self.play(engine, f"skill:wubu:jiu:{harvest_id}", Router({}))
        mark = len(self.texts(engine))
        self.play(engine, f"play:kill:{sha_id}:AI1", Router({}))
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertIn("美洛耶塔喝过的【酒】发作，此【杀】伤害+1。", self.lines(engine, mark))

    def test_a_second_drink_in_one_play_phase_is_not_offered(self) -> None:
        engine = self.scene(DUEL)
        (harvest_id,) = self.give(engine, "P1", "harvest")
        self.play(engine, f"skill:wubu:jiu:{harvest_id}", Router({}))
        (second_id,) = self.give(engine, "P1", "harvest")
        acts = [a.action_id for a in engine.available_actions("P1") if a.intent.card_id == second_id]
        self.assertEqual(acts, [f"play:harvest:{second_id}"])          # the engine's once-a-phase limit gates it


class JiepaiTests(SkillCase):
    def test_a_second_kill_settles_once_more_against_one_target(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"jiepai:target": FIRST})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong"), ("AI1", "flash"),
                                             ("AI1", "jianxiong"), ("P1", "jiepai:target"),
                                             ("AI1", "flash"), ("AI1", "jianxiong")])
        ask = next(request for request in route.asked if request.kind == "jiepai:target")
        self.assertTrue(ask.message.startswith("是否发动【节拍】"))   # 2026-12-26, the user's word: the ask names the skill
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
        route = Router({"jiepai:target": FIRST})
        self.assertTrue(self.play(engine, "play:steal", route))
        acts = [a.action_id for a in engine.available_actions("P1") if a.action_id.startswith("play:steal")]
        self.assertTrue(self.play(engine, acts[0], route))
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["negate", "tao", "shan"], []))
        self.assertIn("【顺手牵羊】对曹操额外结算一次。", self.texts(engine))

    def test_a_chain_as_the_second_trick_is_settled_once_more_and_unties_its_seat(self) -> None:
        """节拍 may settle a 铁索连环 once more (2026-12-24, the user's word: 发动): the seat it named is untied --
        what settling the card again is.  Settled once more against a seat that is not chained, it ties that one,
        the same toggle the card's own settlement is."""
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick, chain = self.give(engine, "P1", "dismantle", "iron_chain")
        self.give(engine, "AI1", "tao")
        route = Router({"dismantle_area": "hand", "jiepai:target": FIRST})
        self.assertTrue(self.play(engine, f"play:dismantle:{trick}:AI1", route))
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, f"play:iron_chain:{chain}:AI1", route))
        self.assertEqual(self.asked(route), [("P1", "dismantle_area"), ("P1", "jiepai:target")])
        self.assertEqual((engine.in_state("AI1", "chained"), engine.times_used("P1", "jiepai:trick", "turn")),
                         (False, 2))                                   # the extra settlement untied the one
        self.assertEqual(self.lines(engine, mark), [
            "美洛耶塔使用【铁索连环】。", "曹操横置武将牌，进入连环状态。", "美洛耶塔发动节拍，节拍：对曹操额外结算一次。",
            "【铁索连环】对曹操额外结算一次。", "曹操重置武将牌，脱离连环状态。"])
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick, chain = self.give(engine, "P1", "dismantle", "iron_chain")
        self.give(engine, "AI1", "tao")
        engine.set_state("AI1", "chained", True)                      # the seat is chained before the card is used
        route = Router({"dismantle_area": "hand", "jiepai:target": FIRST})
        self.assertTrue(self.play(engine, f"play:dismantle:{trick}:AI1", route))
        self.assertTrue(self.play(engine, f"play:iron_chain:{chain}:AI1", route))
        self.assertTrue(engine.in_state("AI1", "chained"))            # untied by the use, tied by the extra one
        self.told(engine, mark, "曹操重置武将牌，脱离连环状态。", "【铁索连环】对曹操额外结算一次。", "曹操横置武将牌，进入连环状态。")

    def test_where_the_skill_is_declined_the_card_settles_once_alone(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha")
        route = Router({"jiepai:target": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "jiepai:target"), 1)
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_it_is_asked_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha", "sha", "sha")
        route = Router({"jiepai:target": FIRST})
        self.assertTrue(self.play(engine, "play:kill", route))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "jiepai:target"), 1)

    def test_a_peach_as_the_second_basic_settles_once_more_on_its_user(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.harm(engine, "AI1", "P1", 1)
        self.harm(engine, "AI1", "P1", 1)                     # the user at 1: both heals count
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "tao"][0]
        route = Router({"jiepai": FIRST})                                # the 桃's own yes: it settles on its user
        self.drive(engine, engine.use_card("P1", card_id), route)
        self.assertEqual(self.asked(route), [("P1", "jiepai")])
        ask = next(request for request in route.asked if request.kind == "jiepai")
        self.assertTrue(ask.message.startswith("是否发动【节拍】"))
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.told(engine, mark, "美洛耶塔使用【桃】。", "美洛耶塔回复1点体力，当前2/3。",
                  "美洛耶塔发动节拍，节拍：对美洛耶塔额外结算一次。", "【桃】对美洛耶塔额外结算一次。",
                  "美洛耶塔回复1点体力，当前3/3。")

    def test_the_wubu_kill_counts_as_a_basic_use_before_the_peach(self) -> None:
        # the user's word of 2026-12-17: the 杀 舞步 deemed is a basic use whatever card stood for it
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.harm(engine, "AI1", "P1", 1)
        steal_id, _tao_id = self.give(engine, "P1", "steal", "tao")
        mark = len(self.texts(engine))
        self.play(engine, f"skill:wubu:sha:{steal_id}", Router({"AI1:flash": "pass"}))
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "tao"][0]
        route = Router({"jiepai": FIRST})
        self.drive(engine, engine.use_card("P1", card_id), route)
        self.assertEqual(self.asked(route), [("P1", "jiepai")])
        self.told(engine, mark, "美洛耶塔发动舞步，使用【杀】。", "美洛耶塔发动节拍，节拍：对美洛耶塔额外结算一次。",
                  "【桃】对美洛耶塔额外结算一次。")
