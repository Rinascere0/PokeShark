"""The skills of 雷电兽 (manectric, the dog with the Mega): 避雷, 静电 and 蓄电."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

TABLE = ("manectric", "guanyu", "lvbu", "machao", "zhaoyun")
"""The table of the scenes: 雷电兽 with 关羽 and 马超 next to it, 吕布 and 赵云 across."""


class BileiTests(SkillCase):
    def test_a_thunder_damage_about_to_land_may_be_cancelled_and_the_hero_recovers_one(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"bilei": YES, "bilei:choose": "cancel"})
        self.assertTrue(self.harm(engine, "AI1", "P1", 3, route, nature="thunder"))
        self.assertEqual(self.asked(route), [("P1", "bilei"), ("P1", "bilei:choose")])
        self.assertEqual(self.hp(engine, "P1"), 3)                                   # nothing lost, one recovered
        self.assertEqual(self.lines(engine, mark), ["雷电兽发动避雷，取消这次伤害，回复一点体力。", "雷电兽回复1点体力，当前3/4。"])

    def test_the_damage_may_be_moved_to_another_player_and_keeps_its_source(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"bilei": YES, "bilei:choose": "move",
                        "bilei:target": lambda request: option(request, value="AI2")})
        self.harm(engine, "AI1", "P1", 2, route, nature="thunder")
        self.assertEqual(self.asked(route), [("P1", "bilei"), ("P1", "bilei:choose"), ("P1", "bilei:target")])
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertEqual(self.hp(engine, "AI2"), 2)
        self.told(engine, mark, "雷电兽发动避雷，将这次伤害转移给吕布。", "吕布受到关羽造成的2点雷属性技能伤害，体力降至2。")

    def test_it_is_asked_of_thunder_only_once_a_phase_and_saying_no_leaves_the_damage(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        route = Router({"bilei": PASS})
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, route)                                     # not thunder: not asked
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), ["雷电兽受到关羽造成的1点技能伤害，体力降至3。"])
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, route, nature="thunder")                   # thunder: asked, refused
        self.assertEqual(self.asked(route), [("P1", "bilei")])
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.lines(engine, mark), ["雷电兽受到关羽造成的2点雷属性技能伤害，体力降至1。"])
        self.assertEqual(engine.times_used("P1", "bilei", "phase"), 0)              # a refusal does not spend it
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        route = Router({"bilei": YES, "bilei:choose": "cancel"})
        self.harm(engine, "AI1", "P1", 1, route, nature="thunder")
        self.assertEqual(self.hp(engine, "P1"), 3)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, route, nature="thunder")        # the second thunder damage of the phase
        self.assertEqual(self.asked(route), [("P1", "bilei"), ("P1", "bilei:choose")])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.lines(engine, mark), ["雷电兽受到关羽造成的1点雷属性技能伤害，体力降至2。"])


class JingdianTests(SkillCase):
    def armed(self, engine, cost) -> None:
        self.acted(engine, "skill:jingdian",
                   Router({"jingdian:cost": lambda request: option(request, value=cost)}))

    def test_the_next_damage_of_the_phase_is_thunder_and_the_promise_is_spent_by_it(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        tao = self.give(engine, "P1", "tao", "sha", "sha")[0]
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.armed(engine, tao)
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "sha"])
        self.assertEqual(self.lines(engine, mark), ["雷电兽发动静电，弃置【桃】。",
                                                    "雷电兽发动静电，静电：你于本阶段的下一次伤害变为雷属性。"])
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [])                        # not asked of the hero's own thunder damage
        self.assertEqual(self.lines(engine, mark), ["雷电兽使用【杀】。", "【杀】已锁定关羽为实际目标。",
                                                    "关羽受到雷电兽造成的1点雷属性杀伤害，体力降至3。",
                                                    "雷电兽发动静电，静电：本阶段的下一次伤害已变为雷属性。"])
        self.assertEqual(engine.flag("P1", "jingdian:thunder"), 1)
        self.assertIsNone(engine.flag("P1", "jingdian_next"))
        self.assertFalse(engine.in_state("P1", "lightning"))
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.lines(engine, mark), ["关羽受到雷电兽造成的1点技能伤害，体力降至2。"])   # the may is spent

    def test_the_promise_expires_with_the_phase_and_the_button_is_there_again(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.armed(engine, self.cards(engine, "P1")[0])
        self.assertTrue(engine.in_state("P1", "lightning"))
        # armed, the button is gone: arming twice is not a thing
        self.assertEqual([item for item in self.action_ids(engine) if "jingdian" in item], [])
        self.finish_turn(engine, Router())
        self.assertIsNone(engine.flag("P1", "jingdian_next"))          # the phase took the promise with it
        self.assertFalse(engine.in_state("P1", "lightning"))
        self.assertTrue(any("jingdian" in item for item in self.action_ids(engine)))

    def test_a_blow_of_another_phase_is_not_the_armed_one_and_declining_is_silent(self) -> None:
        # the promise is bought in the play phase and dies with it: the harm of another seat's turn is plain
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "P1", "AI1", 1, route)                       # not armed: a plain blow
        self.assertEqual(self.lines(engine, mark), ["关羽受到雷电兽造成的1点技能伤害，体力降至3。"])
        self.assertEqual(engine.flag("P1", "jingdian:thunder"), None)

    def test_after_the_awaken_there_is_no_button(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        engine.set_flag("P1", "jingdian_locked", True)                 # 蓄电 happened
        self.assertEqual([item for item in self.action_ids(engine) if "jingdian" in item], [])


class XudianTests(SkillCase):
    def test_three_thunder_damage_dealt_awaken_the_hero_and_its_damage_is_thunder_from_then_on(self) -> None:
        engine = self.scene(("manectric", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha", "sha")
        self.clear_hand(engine, "AI1")
        self.acted(engine, "skill:jingdian", Router({"jingdian:cost": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"bilei": PASS})
        self.harm(engine, "P1", "AI1", 3, route)
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
        self.assertTrue(engine.spent("P1", "xudian"))
        # 静电 is locked now
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        self.told(engine, mark, "关羽受到雷电兽造成的3点雷属性技能伤害，体力降至1。", "雷电兽发动静电，静电：本阶段的下一次伤害已变为雷属性。",
                  "雷电兽发动蓄电，造成了至少3点雷属性伤害：减1点体力上限，更新【静电】。",
                  "雷电兽减1点体力上限（当前3/3）。", "【静电】更新为锁定技：其造成的伤害均为雷属性。")
        engine._player("AI1").hp = 4
        self.finish_turn(engine, Router())                               # a play phase of its own, no button pressed
        mark = len(self.texts(engine))
        route = Router({"bilei": PASS})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.lines(engine, mark), ["关羽受到雷电兽造成的1点雷属性技能伤害，体力降至3。"])
        self.assertEqual(self.said(engine, "发动蓄电"), 1)                            # once a game
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
