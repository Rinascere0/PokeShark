"""The skills of 摔角鹰人 (hawlucha): 杂耍 and 轻身."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

FIVE = ("hawlucha", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""


class ZashuaTests(SkillCase):
    def test_any_card_of_the_areas_is_used_as_a_kill_with_up_to_two_more_targets(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.equip(engine, "P1", "qinggang_sword")                          # a reach of two
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"zashua:card": lambda request: option(request, words="桃"),
                        "zashua:extra": ("target:AI2", "target:AI3")})
        self.play(engine, "skill:zashua:AI1", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [3, 3, 3, 4])
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["shan", "qinggang_sword"])
        self.assertEqual(self.action_ids(engine), [])                        # the 杀 of the phase is used
        self.assertEqual(self.asked(route), [("P1", "zashua:card"), ("P1", "zashua:extra")])
        self.told(engine, mark, "摔角鹰人发动杂耍，将【桃】", "当【杀】对关羽使用。", "摔角鹰人发动杂耍，使用【杀】。",
                   "【杀】已锁定关羽为实际目标。", "【杀】已锁定张飞为实际目标。", "【杀】已锁定赵云为实际目标。")

    def test_the_last_equipment_card_makes_the_kill_two(self) -> None:
        engine = self.scene(("hawlucha", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        mark = len(self.texts(engine))
        route = Router({"zashua:card": FIRST, "zashua:extra": PASS, "qingshen": PASS})
        self.play(engine, "skill:zashua:AI1", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.kinds(engine, "P1", equipment=True), [])
        self.told(engine, mark, "摔角鹰人发动杂耍，将【诸葛连弩】", "摔角鹰人发动杂耍，此牌是装备区内最后一张牌，伤害+1。",
                   "关羽受到摔角鹰人造成的2点杀伤害，体力降至2。")

    def test_it_answers_as_a_flash_and_as_a_kill(self) -> None:
        engine = self.scene(("hawlucha", "guanyu"))
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "sha", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, category="flash"),
                        "duel_kill": lambda request: option(request, category="kill"), "qingshen": PASS})
        self.play(engine, "play:kill", route, seat="AI1")
        self.play(engine, "play:duel", route, seat="AI1")
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))
        self.assertEqual(self.kinds(engine, "P1", equipment=True), [])
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.assertEqual(self.asked(route), [("P1", "flash"), ("P1", "duel_kill"), ("P1", "qingshen")])
        self.told(engine, mark, "摔角鹰人发动【杂耍】，以此牌当【闪】打出。", "摔角鹰人发动【杂耍】，以此牌当【杀】打出。",
                   "摔角鹰人为决斗打出第1张【杀】。", "关羽未能打出【杀】，受到摔角鹰人造成的1点伤害。")


class QingshenTests(SkillCase):
    def losing_the_crossbow(self, engine, answers: dict) -> None:
        """The hero, a 诸葛连弩 its only equipment card, uses it by 杂耍 as a 杀 at 关羽, which lets the 杀 through."""
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "AI1", "shan")
        self.play(engine, "skill:zashua:AI1",
                  Router({"zashua:card": FIRST, "zashua:extra": PASS, "AI1:flash": PASS, **answers}))

    def test_in_its_own_turn_an_extra_play_phase_follows_the_play_phase_and_saying_no_adds_none(self) -> None:
        engine = self.scene(("hawlucha", "guanyu"))
        mark = len(self.texts(engine))
        self.losing_the_crossbow(engine, {"qingshen": YES})
        self.assertEqual(engine._extra_plays, {"P1": 1})
        self.assertEqual(engine.state.phase, GamePhase.PLAY)                # still the first play phase
        self.told(engine, mark, "摔角鹰人发动轻身，该阶段结束后执行一个额外的出牌阶段。")
        self.give(engine, "P1", "draw_two")
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router())
        self.assertEqual((engine.state.turn_number, engine.state.current_player_id, engine.state.phase), (3, "P1", GamePhase.PLAY))
        self.assertEqual(engine._extra_plays, {"P1": 0})
        self.assertEqual(len(self.action_ids(engine)), 1)                   # a play phase of its own, in the same turn
        self.told(engine, mark, "摔角鹰人执行一个额外的出牌阶段。")
        engine = self.scene(("hawlucha", "guanyu"))
        self.losing_the_crossbow(engine, {"qingshen": PASS})                # saying no: no phase is added
        self.assertEqual(engine._extra_plays, {})
        self.assertEqual(self.said(engine, "轻身"), 0)

    def test_outside_its_turn_it_draws_two(self) -> None:
        engine = self.scene(("hawlucha", "guanyu"))
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"qingshen": YES})
        self.play(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(self.zone(engine, crossbow), "discard_pile")
        self.assertEqual(self.asked(route), [("AI1", "dismantle_area"), ("P1", "qingshen")])
        self.told(engine, mark, "摔角鹰人发动轻身，摸两张牌。", "摔角鹰人摸2张牌。", "过河拆桥弃置摔角鹰人的【诸葛连弩】。")

    def test_a_plain_hand_discard_is_no_qingshen_and_a_many_discard_names_its_equipment(self) -> None:
        # the discard phase's one fire for many cards carried no equip field and 轻身 crashed reading it
        engine = self.scene(("hawlucha", "guanyu"))
        self.give(engine, "P1", *(["tao"] * 8))                    # far over the hand limit
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "qingshen"], [])
        self.assertEqual(self.said(engine, "轻身"), 0)              # hand cards only: the skill is silent
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        mark = len(self.texts(engine))
        route = Router({"qingshen": YES})
        self.drive(engine, engine._discard_many_with_loss_triggers((crossbow,)), route)
        self.assertEqual(self.asked(route), [("P1", "qingshen")])

    def test_not_asked_while_another_equipment_card_stays(self) -> None:
        engine = self.scene(("hawlucha", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow", "renwang_shield")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"dismantle_area": "equipment",
                        "dismantle_visible_card": lambda request: option(request, words="诸葛连弩")})
        self.play(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["renwang_shield"])
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual(self.asked(route), [("AI1", "dismantle_area"), ("AI1", "dismantle_visible_card")])
