"""The skills of 烈焰猴 (infernape): 点燃, 猛火 and the 灼炎 it grants."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class DianranTests(SkillCase):
    def test_the_next_sha_deals_fire_and_may_strip_an_equipment_of_the_one_it_hurt(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        self.equip(engine, "P1", "crossbow")
        self.clear_hand(engine, "AI1")
        # nothing red
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "crossbow")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:dianran", Router({"dianran:cost": FIRST}))
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "shan"])                # the first red card went
        self.assertEqual(self.lines(engine, mark), ["烈焰猴发动点燃，弃置【桃】。"])
        mark = len(self.texts(engine))
        route = Router({"dianran:strip": FIRST, "flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "dianran:strip")])
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), [])           # the weapon stripped
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "烈焰猴使用【杀】。", "关羽受到烈焰猴造成的1点火属性杀伤害，体力降至3。")

    def test_it_is_once_a_play_phase(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.clear_hand(engine, "AI1")
        self.acted(engine, "skill:dianran", Router({"dianran:cost": FIRST}))
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])
        self.assertNotIn("skill:dianran", self.action_ids(engine))      # once a play phase
        self.assertEqual(engine.times_used("P1", "dianran", "play"), 1)

    def test_it_is_the_next_sha_only_and_the_strip_may_be_refused(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        tao = self.give(engine, "P1", "sha", "sha", "tao")[2]
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "crossbow")
        self.acted(engine, "skill:dianran", Router({"dianran:cost": lambda request: option(request, value=tao)}))
        mark = len(self.texts(engine))
        route = Router({"dianran:strip": PASS, "flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "dianran:strip")])
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["crossbow"])  # kept: the hero refused
        self.assertEqual(self.lines(engine, mark), ["烈焰猴使用【杀】。", "【杀】已锁定关羽为实际目标。",
                                                    "关羽受到烈焰猴造成的1点火属性杀伤害，体力降至3。"])
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", route)                                    # the 杀 after it is an ordinary one
        self.assertEqual(self.asked(route), [("P1", "dianran:strip")])
        self.assertEqual(self.lines(engine, mark), ["烈焰猴使用【杀】。", "【杀】已锁定关羽为实际目标。",
                                                    "关羽受到烈焰猴造成的1点杀伤害，体力降至2。"])


class MenghuoTests(SkillCase):
    def test_dying_lowers_the_most_vigour_sets_the_vigour_to_the_lowest_on_the_table_and_locks_dianran(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"menghuo": YES})
        self.assertTrue(self.harm(engine, "AI1", "P1", 5, route))
        self.assertEqual(self.asked(route), [("P1", "menghuo")])
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
        self.assertEqual(engine.skills_of("P1"), ("dianran", "menghuo", "zhuoyan"))
        self.assertEqual(list(engine._extra_turns), ["P1"])
        # 点燃 is locked now: no button, though a red 桃 is in hand
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        self.told(engine, mark, "烈焰猴发动猛火，濒死：减1点体力上限，将体力变为等同于全场最少者（4），更新【点燃】，获得【灼炎】。",
                  "烈焰猴减1点体力上限（当前-1/3）。", "烈焰猴的体力变为3。", "烈焰猴获得【灼炎】。",
                  "【点燃】更新为锁定技：其使用【杀】或【万箭齐发】造成的伤害均为火焰伤害。", "烈焰猴脱离濒死。")
        mark = len(self.texts(engine))
        route = Router({"zhuoyan": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "zhuoyan")])
        self.assertEqual(self.lines(engine, mark), ["烈焰猴使用【杀】。", "【杀】已锁定关羽为实际目标。",
                                                    "关羽受到烈焰猴造成的1点火属性杀伤害，体力降至3。"])  # fire, no card paid

    def test_refusing_costs_the_extra_turn_and_it_happens_once_a_game(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.clear_hand(engine, "AI1")
        engine._player("AI1").hp = 2
        route = Router({"menghuo": PASS})
        self.assertTrue(self.harm(engine, "AI1", "P1", 4, route))
        self.assertEqual(self.asked(route), [("P1", "menghuo")])
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (2, 3))  # the lowest on the table
        self.assertEqual(list(engine._extra_turns), [])
        self.assertTrue(engine.spent("P1", "menghuo"))
        mark = len(self.texts(engine))
        route = Router()
        self.assertFalse(self.harm(engine, "AI1", "P1", 2, route))                   # dying again: nothing is left
        self.assertEqual(self.asked(route), [("P1", "rescue")])                      # the 桃 were offered, 猛火 not
        self.told(engine, mark, "烈焰猴阵亡，身份公开。", "对局结束：对方胜利。")

    def test_the_extra_turn_comes_at_once_before_the_next_players_turn(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.harm(engine, "AI1", "P1", 5, Router({"menghuo": YES}))
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), ["烈焰猴的回合结束。", "烈焰猴的回合开始。", "烈焰猴摸了2张牌。"])
        self.assertEqual(engine.state.current_player_id, "P1")                       # not 关羽's turn yet
        self.assertEqual(engine.state.turn_number, 4)


class ZhuoyanTests(SkillCase):
    def test_a_fire_damage_is_one_more_where_the_target_has_more_vigour(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        self.harm(engine, "AI1", "P1", 5, Router({"menghuo": PASS}))                 # 灼炎 is gained with 猛火
        self.assertEqual(self.hp(engine, "P1"), 3)                                   # 关羽 has 4
        mark = len(self.texts(engine))
        route = Router({"zhuoyan": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "zhuoyan")])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.lines(engine, mark), ["烈焰猴使用【杀】。", "【杀】已锁定关羽为实际目标。",
                                                    "烈焰猴发动灼炎，令该伤害+1。",   # the effect says the skill's name (2026-12-27)
                                                    "关羽受到烈焰猴造成的2点火属性杀伤害，体力降至2。"])

    def test_it_is_asked_of_fire_damage_only_and_only_where_the_target_has_more_vigour(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        engine.gain("P1", "zhuoyan")
        engine._player("P1").hp = 2
        route = Router({"zhuoyan": YES})
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, route)                                     # not fire
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), ["关羽受到烈焰猴造成的1点技能伤害，体力降至3。"])
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, route, nature="fire")                      # 关羽 has 3, the hero 2
        self.assertEqual(self.asked(route), [("P1", "zhuoyan")])
        self.assertEqual(self.lines(engine, mark), ["烈焰猴发动灼炎，令该伤害+1。",
                                                    "关羽受到烈焰猴造成的2点火属性技能伤害，体力降至1。"])
        engine._player("AI1").hp = 2                                                 # as much as the hero: not more
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, route, nature="fire")
        self.assertEqual(self.asked(route), [("P1", "zhuoyan")])                     # asked once only
        self.assertEqual(self.lines(engine, mark), ["关羽受到烈焰猴造成的1点火属性技能伤害，体力降至1。"])
