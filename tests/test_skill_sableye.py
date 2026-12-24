"""The skills of 勾魂眼 (sableye): 恶作 and 魔装."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class EzuoTests(SkillCase):
    def test_a_peach_used_as_a_duel_hurts_and_the_hurt_one_uses_a_sha_back(self) -> None:
        engine = self.scene(("sableye", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha", "shan")
        mark = len(self.texts(engine))
        route = Router({"ezuo:card": FIRST, "ezuo:kind": "duel",
                        "ezuo:target": lambda request: option(request, value="AI1"), "ask:ezuo": YES})
        self.acted(engine, "skill:ezuo", route)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])              # one 桃 was the 决斗
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hp(engine, "P1"), 2)                       # the 杀 came back
        self.assertEqual(self.asked(route), [("P1", "ezuo:card"), ("P1", "ezuo:kind"), ("P1", "ezuo:target"),
                                             ("AI1", "duel_kill"), ("AI1", "ask:ezuo")])
        self.told(engine, mark, "勾魂眼发动恶作，使用【决斗】。", "关羽受到勾魂眼造成的1点决斗伤害",
                  "关羽视为使用【杀】对勾魂眼。", "勾魂眼受到关羽造成的1点杀伤害")
        # once a play phase: no button is left, though a red 桃 is in hand
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])

    def test_the_hurt_one_may_refuse(self) -> None:
        engine = self.scene(("sableye", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha", "shan")
        mark = len(self.texts(engine))
        route = Router({"ezuo:card": FIRST, "ezuo:kind": "duel",
                        "ezuo:target": lambda request: option(request, value="AI1"), "ask:ezuo": PASS})
        self.acted(engine, "skill:ezuo", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hp(engine, "P1"), 3)                       # no 杀 came
        self.assertEqual(self.kinds(engine, "AI1"), ["sha", "shan"])
        self.assertEqual(self.asked(route)[3:], [("AI1", "duel_kill"), ("AI1", "ask:ezuo")])
        self.told(engine, mark, "勾魂眼发动恶作，使用【决斗】。", "关羽受到勾魂眼造成的1点决斗伤害")
        self.assertEqual(self.said(engine, "视为使用【杀】对勾魂眼"), 0)

    def test_a_peach_answered_as_a_nullification_is_the_use_of_the_play_phase(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        self.give(engine, "P1", "draw_two", "draw_two")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", "tao")
        route = Router({"AI1:nullification": lambda request: option(request, category="negate")})
        mark = len(self.texts(engine))
        self.acted(engine, "play:draw_two", route)
        self.assertEqual(self.hand_count(engine, "P1"), 1)               # the first 无中生有 drew nothing
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])
        self.told(engine, mark, "勾魂眼发动【恶作】，以此牌当【无懈可击】使用", "无懈响应链结束，当前目标的锦囊效果被抵消。")
        self.acted(engine, "play:draw_two", route)
        self.assertEqual(self.hand_count(engine, "P1"), 2)               # the second drew two: not offered again
        self.assertEqual(self.asked(route), [("AI1", "nullification")])


class MozhuangTests(SkillCase):
    def test_a_dismantlement_is_turned_for_a_same_colour_hand_card(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", suit="spades")
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", suit="clubs")
        mark = len(self.texts(engine))
        route = Router({"dismantle_area": "hand", "mozhuang:cost": FIRST})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual(self.kinds(engine, "P1"), [])                    # its own last card was thrown away
        self.assertEqual(self.kinds(engine, "AI1"), [])                   # the 决斗 went for the cost
        self.assertEqual([kind for _, kind in self.asked(route)],
                         ["mozhuang:cost", "dismantle_area"])
        self.told(engine, mark, "关羽使用【过河拆桥】。", "勾魂眼发动魔装，弃置【决斗】。",
                  "勾魂眼发动魔装，将目标转移为关羽。", "过河拆桥弃置关羽的【桃】。")

    def test_saying_no_leaves_the_trick_where_it_was_and_the_second_trick_is_not_turned(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", suit="spades")
        self.give(engine, "P1", "steal", suit="spades")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", suit="clubs")
        mark = len(self.texts(engine))
        route = Router({"dismantle_area": "hand", "mozhuang:cost": FIRST})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual([kind for _, kind in self.asked(route)], ["mozhuang:cost", "dismantle_area"])
        self.assertEqual(self.kinds(engine, "AI1"), [])                   # the 决斗 paid for the turn's 魔装
        self.assertEqual(self.kinds(engine, "P1"), [])                    # the turned trick threw the hero's own card
        self.give(engine, "P1", "steal", suit="spades")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", suit="clubs")
        route = Router({"steal_area": "hand", "mozhuang": YES})
        self.acted(engine, "play:steal", route)                           # a black steal with a black card to pay: not asked
        self.assertEqual([kind for _, kind in self.asked(route) if "mozhuang" in kind], [])   # once a turn
        self.assertEqual(self.kinds(engine, "AI1"), [])
        self.assertEqual(self.kinds(engine, "P1"), ["duel"])

    def test_no_same_colour_hand_card_brings_no_prompt(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", suit="spades")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")                                   # a red card only: nothing to pay with
        route = Router({"dismantle_area": "hand", "mozhuang": YES})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual([kind for _, kind in self.asked(route) if "mozhuang" in kind], [])
        self.assertEqual(self.kinds(engine, "AI1"), [])

    def test_a_chain_that_names_one_seat_is_turned_and_one_that_names_two_is_not(self) -> None:
        """铁索连环 names its seats since 2026-12-24 (the user's word: 铁索应该有目标), so 魔装 hears it: where the
        chain names the hero alone it is a 单目标非延时锦囊 and is turned for a same-colour hand card; a chain that
        names two seats is not (群锦囊不改)."""
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        chain = self.give(engine, "P1", "iron_chain", suit="spades")[0]
        self.give(engine, "P1", "tao")
        duel = self.give(engine, "AI1", "duel", suit="clubs")[0]
        mark = len(self.texts(engine))
        route = Router({"mozhuang:cost": FIRST})
        self.acted(engine, f"play:iron_chain:{chain}:AI1", route)
        self.assertEqual(self.asked(route), [("AI1", "mozhuang:cost")])
        self.assertEqual((engine.in_state("AI1", "chained"), engine.in_state("P1", "chained")), (False, True))
        self.assertEqual((self.zone(engine, duel), engine.times_used("AI1", "mozhuang", "turn")), ("discard_pile", 1))
        self.assertEqual(self.lines(engine, mark), [
            "关羽使用【铁索连环】。", "勾魂眼发动魔装，弃置【决斗】。", "勾魂眼发动魔装，将目标转移为关羽。",
            "关羽横置武将牌，进入连环状态。"])
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        chain = self.give(engine, "P1", "iron_chain", suit="spades")[0]
        self.give(engine, "P1", "tao")
        duel = self.give(engine, "AI1", "duel", suit="clubs")[0]
        mark = len(self.texts(engine))
        route = Router({"mozhuang:cost": FIRST})
        self.acted(engine, f"play:iron_chain:{chain}:P1:AI1", route)   # the chain names both seats of the duel
        self.assertEqual(self.asked(route), [])
        self.assertEqual((engine.in_state("AI1", "chained"), engine.in_state("P1", "chained")), (True, True))
        self.assertEqual((self.zone(engine, duel), engine.times_used("AI1", "mozhuang", "turn")), ("AI1.hand", 0))
        self.assertEqual(self.lines(engine, mark), [
            "关羽使用【铁索连环】。", "关羽横置武将牌，进入连环状态。", "勾魂眼横置武将牌，进入连环状态。"])

    def test_a_sha_is_not_turned(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": FIRST})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)                       # answered as any 杀 is
        self.assertEqual(self.kinds(engine, "AI1"), [])
        self.assertEqual(self.asked(route), [("AI1", "flash")])
        self.told(engine, mark, "【杀】已锁定勾魂眼为实际目标。", "勾魂眼打出或视为打出【闪】。")
        self.assertEqual(self.said(engine, "发动魔装"), 0)
