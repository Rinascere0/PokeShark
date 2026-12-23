"""The skills of 巨钳螳螂 (scizor): 技师 and 飞弹."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class JishiTests(SkillCase):
    def test_a_sha_used_as_a_duel_is_negatable_and_the_group_is_spent_for_the_turn(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "negate", "sha", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:jishi:duel", route)
        # the 决斗 of the skill can be met with 无懈可击 now, and 关羽 answers it or takes the damage
        self.assertEqual(self.asked(route), [("AI1", "nullification"), ("AI1", "duel_kill")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "AI1"), ["negate", "sha", "shan"])
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "tao"])
        self.told(engine, mark, "巨钳螳螂发动技师，使用【决斗】。",
                  "关羽受到巨钳螳螂造成的1点决斗伤害，体力降至3。")
        # the 杀/决斗 pair is spent for the turn: the 杀 no longer turns into a 决斗
        self.assertEqual(sorted({action.split(":card:")[0] for action in self.action_ids(engine)}),
                         ["play:kill", "skill:jishi:peach_garden"])

    def test_a_duel_used_as_a_kill_cannot_be_answered_with_a_flash_and_spends_the_pair(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.give(engine, "AI1", "shan", "tao")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:jishi:sha", route)
        self.assertEqual(self.asked(route), [])                             # no 闪 may answer it
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "巨钳螳螂发动技师，使用【杀】。",
                  "关羽受到巨钳螳螂造成的1点杀伤害，体力降至3。")
        self.give(engine, "P1", "sha")
        self.assertFalse(any(a.split(":card:")[0] == "play:duel" for a in self.action_ids(engine)))
        self.finish_turn(engine, Router())                                  # the pair was spent by the 杀
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.assertTrue(any(a.split(":card:")[0] == "skill:jishi:sha" for a in self.action_ids(engine)))
        # the next turn the pair is there again

    def test_a_shan_answered_as_a_nullification_may_be_met_and_the_swap_is_spent_for_the_turn(self) -> None:
        engine = self.scene(("guanyu", "scizor"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", "dismantle")
        self.give(engine, "AI1", "shan", "shan", "tao")
        mark = len(self.texts(engine))
        route = Router({"AI1:nullification": lambda request: option(request, category="negate")})
        self.acted(engine, "play:dismantle", route)
        self.assertEqual(self.asked(route), [("AI1", "nullification")])
        self.assertEqual(self.kinds(engine, "AI1"), ["shan", "tao"])
        self.assertEqual(self.hand_count(engine, "P1"), 1)
        self.told(engine, mark, "关羽使用【过河拆桥】。", "巨钳螳螂发动【技师】，以此牌当【无懈可击】使用",
                  "无懈响应链结束，当前目标的锦囊效果被抵消。")
        mark = len(self.texts(engine))
        self.acted(engine, "play:dismantle", route)                            # the second 闪 is not offered
        self.assertEqual(self.asked(route)[1:], [("P1", "dismantle_area")])
        self.assertEqual(self.kinds(engine, "AI1"), ["shan"])
        self.told(engine, mark, "关羽使用【过河拆桥】。", "过河拆桥弃置巨钳螳螂的【桃】。")

    def test_a_nullification_answered_as_a_shan_and_a_peach_garden_as_a_peach_when_dying(self) -> None:
        engine = self.scene(("guanyu", "scizor"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "negate", "tao")
        mark = len(self.texts(engine))
        route = Router({"AI1:flash": lambda request: next(item.choice_id for item in request.options
                                                          if item.choice_id.startswith("jishi:"))})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])
        self.told(engine, mark, "【杀】已锁定巨钳螳螂为实际目标。", "巨钳螳螂发动【技师】，以此牌当【闪】打出。")
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "peach_garden", "tao")
        self.clear_hand(engine, "AI1")
        engine._player("P1").hp = 1
        mark = len(self.texts(engine))
        route = Router({"rescue": lambda request: next(item.choice_id for item in request.options
                                                       if item.choice_id.startswith("jishi:"))})
        self.assertTrue(self.harm(engine, "AI1", "P1", 1, route))
        self.assertEqual(self.asked(route), [("P1", "rescue")])
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.told(engine, mark, "巨钳螳螂受到关羽造成的1点技能伤害，体力降至0。", "巨钳螳螂发动技师，以此牌当【桃】救援巨钳螳螂。",
                  "巨钳螳螂脱离濒死。")

    def test_a_peach_used_as_a_peach_garden_may_be_met_with_a_nullification(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "negate")
        engine._player("P1").hp = 2
        engine._player("AI1").hp = 3
        mark = len(self.texts(engine))
        route = Router({"AI1:nullification": lambda request: option(request, category="negate")})
        self.acted(engine, "skill:jishi:peach_garden", route)
        self.assertEqual(self.asked(route), [("AI1", "nullification")])
        # the 无懈可击 protects one target: the hero it names stays unhealed, the other is healed
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 4))
        self.told(engine, mark, "巨钳螳螂发动技师，使用【桃园结义】。",
                  "无懈响应链结束，当前目标的锦囊效果被抵消。")

    def test_each_pair_counts_for_itself(self) -> None:
        engine = self.scene(("guanyu", "scizor"))
        self.clear_hand(engine)
        self.give(engine, "P1", "dismantle", "duel")
        self.give(engine, "AI1", "shan", "duel")
        mark = len(self.texts(engine))
        route = Router({"AI1:nullification": lambda request: option(request, category="negate"),
                        "AI1:duel_kill": lambda request: next(item.choice_id for item in request.options
                                                              if item.choice_id.startswith("jishi:"))})
        self.acted(engine, "play:dismantle", route)                        # the 闪/无懈 pair answers, and is spent
        self.assertEqual(self.kinds(engine, "AI1"), ["duel"])
        self.acted(engine, "play:duel", route)                             # the 杀/决斗 pair is another pair
        self.assertEqual(self.kinds(engine, "AI1"), [])
        self.assertEqual(self.hp(engine, "P1"), 3)                         # 关羽 has no 杀 left to answer with
        self.told(engine, mark, "巨钳螳螂发动【技师】，以此牌当【无懈可击】使用",
                  "巨钳螳螂发动【技师】，以此牌当【杀】打出。")
