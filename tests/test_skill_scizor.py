"""The skills of 巨钳螳螂 (scizor): 技师 and 飞弹."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class JishiTests(SkillCase):
    def test_a_sha_used_as_a_duel_cannot_be_answered_and_the_swap_is_spent_for_the_phase(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "negate", "sha", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [])                                 # no 无懈可击, no 杀: nothing is asked
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "AI1"), ["negate", "sha", "shan"])
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "tao"])
        self.told(engine, mark, "巨钳螳螂发动技师，使用【决斗】。", "【决斗】不可被【无懈可击】响应。",
                  "关羽不可响应此牌，未能打出【杀】。", "关羽受到巨钳螳螂造成的1点决斗伤害，体力降至3。")
        self.assertEqual(sorted({action.split(":card:")[0] for action in self.action_ids(engine)}),
                         ["play:kill", "play:peach_garden"])                  # the other swaps are still to be had

    def test_a_shan_answered_as_a_nullification_cannot_be_answered_and_the_swap_is_spent_for_the_phase(self) -> None:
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
                  "此【无懈可击】不可被响应，响应链结束。", "无懈响应链结束，当前目标的锦囊效果被抵消。")
        mark = len(self.texts(engine))
        self.acted(engine, "play:dismantle", route)                            # the second 闪 is not offered
        self.assertEqual(self.asked(route)[1:], [("P1", "dismantle_area")])
        self.assertEqual(self.kinds(engine, "AI1"), ["shan"])
        self.told(engine, mark, "关羽使用【过河拆桥】。", "过河拆桥弃置巨钳螳螂的一张隐藏手牌。")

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

    def test_a_peach_used_as_a_peach_garden_cannot_be_answered_by_a_nullification(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "negate")
        engine._player("P1").hp = 2
        engine._player("AI1").hp = 3
        mark = len(self.texts(engine))
        route = Router({"AI1:nullification": lambda request: option(request, category="negate")})
        self.acted(engine, "play:peach_garden", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.kinds(engine, "AI1"), ["negate"])
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.told(engine, mark, "巨钳螳螂发动技师，使用【桃园结义】。", "【桃园结义】不可被【无懈可击】响应。",
                  "桃园结义令巨钳螳螂回复1点体力。", "桃园结义令关羽回复1点体力。")


class FeidanTests(SkillCase):
    def test_the_shot_hurts_ends_the_turn_at_once_and_spends_the_skill(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        engine._player("AI1").hp = 3                                          # no more than the hero's
        mark = len(self.texts(engine))
        route = Router({"feidan": YES, "feidan:cost": FIRST,
                        "feidan:target": lambda request: option(request, value="AI1")}, default=PASS)
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "feidan"), ("P1", "feidan:cost"), ("P1", "feidan:target")])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertTrue(engine.spent("P1", "feidan"))
        self.told(engine, mark, "巨钳螳螂发动飞弹，弃置【杀】。", "关羽受到巨钳螳螂造成的1点技能伤害，体力降至2。",
                  "巨钳螳螂的回合立即结束。", "巨钳螳螂的回合结束。", "关羽的回合开始。", "巨钳螳螂的回合开始。", "巨钳螳螂摸了2张牌。")
        # its turn ended at once, without a discard phase: this is the play phase of its next turn
        self.assertEqual((engine.state.current_player_id, engine.state.phase), ("P1", GamePhase.PLAY))

    def test_a_target_that_dies_resets_the_skill(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        engine._player("AI1").hp = 1
        mark = len(self.texts(engine))
        route = Router({"feidan": YES, "feidan:cost": FIRST,
                        "feidan:target": lambda request: option(request, value="AI1")}, default=PASS)
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "feidan"), ("P1", "feidan:cost"), ("P1", "feidan:target"),
                                             ("AI1", "rescue")])
        self.assertFalse(engine._player("AI1").alive)
        self.assertFalse(engine.spent("P1", "feidan"))                         # to be used again
        self.assertEqual(engine.times_used("P1", "feidan", "game"), 0)
        self.told(engine, mark, "巨钳螳螂发动飞弹，弃置【杀】。", "关羽阵亡，身份公开。", "对局结束：玩家阵营胜利。", "巨钳螳螂重置飞弹。")

    def test_nothing_is_asked_without_a_target_of_no_more_vigour_and_saying_no_ends_nothing(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"feidan": YES})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                                # 关羽 has more vigour than the hero
        engine._player("AI1").hp = 3
        route = Router({"feidan": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "feidan")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])
        self.assertFalse(engine.spent("P1", "feidan"))
        self.assertEqual(engine.state.phase, GamePhase.PLAY)                   # the turn goes on
        self.assertEqual(self.said(engine, "飞弹"), 0)
