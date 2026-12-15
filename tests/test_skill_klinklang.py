"""The skills of 齿轮怪 (klinklang): 换挡 and 飞盘."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase

DUEL = ("klinklang", "caocao")


class HuandangTests(SkillCase):
    def test_the_game_begins_with_two_teeth(self) -> None:
        engine = self.scene(DUEL)
        self.assertEqual((engine.flag("P1", "chi"), engine.in_state("P1", "chi")), (2, True))

    def test_with_two_teeth_the_extra_play_phase_is_asked_then_the_draw_comes(self) -> None:
        engine = self.scene(DUEL)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"huandang": "yes"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "huandang")])
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动换挡，执行一个额外出牌阶段。",
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
        ])
        self.assertEqual(engine._extra_plays.get("P1"), 1)
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)

    def test_saying_no_leaves_only_the_draw(self) -> None:
        engine = self.scene(DUEL)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"huandang": "pass"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
        ])
        self.assertEqual(engine._extra_plays.get("P1", 0), 0)
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)

    def test_with_one_tooth_there_is_no_extra_phase_to_ask_for(self) -> None:
        engine = self.scene(DUEL)
        self.play(engine, "skill:feipan:AI1", Router({"feipan:how": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"huandang": "yes"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                   # one 【齿】: no extra play phase
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
        ])
        self.assertEqual(engine.flag("P1", "chi"), 1)

    def test_without_teeth_neither_comes(self) -> None:
        engine = self.scene(DUEL)
        self.play(engine, "skill:feipan:AI1", Router({"feipan:how": "2"}))
        mark = len(self.texts(engine))
        route = Router({"huandang": "yes"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])
        self.assertFalse(engine.in_state("P1", "chi"))


class FeipanTests(SkillCase):
    def test_it_spends_the_teeth_chosen_as_damage_on_one_seat(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"feipan:how": "2"})
        self.play(engine, "skill:feipan:AI1", route)
        self.assertEqual(self.asked(route), [("P1", "feipan:how")])
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动飞盘，移除2枚【齿】，对曹操造成2点伤害。",
            "曹操受到齿轮怪造成的2点技能伤害，体力降至2。",
        ])
        self.assertFalse(engine.flag("P1", "chi"))                # both spent
        self.assertFalse(engine.in_state("P1", "chi"))
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_one_tooth_is_one_damage_and_the_state_stands(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"feipan:how": FIRST})
        self.play(engine, "skill:feipan:AI1", route)
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动飞盘，移除1枚【齿】，对曹操造成1点伤害。",
            "曹操受到齿轮怪造成的1点技能伤害，体力降至3。",
        ])
        self.assertEqual((engine.flag("P1", "chi"), engine.in_state("P1", "chi")), (1, True))
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_without_teeth_left_the_skill_is_not_ready_any_more(self) -> None:
        engine = self.scene(DUEL)
        self.play(engine, "skill:feipan:AI1", Router({"feipan:how": FIRST}))
        self.play(engine, "skill:feipan:AI1", Router({"feipan:how": FIRST}))
        self.assertFalse(engine.in_state("P1", "chi"))            # the last 【齿】 went with the second
        mark = len(self.texts(engine))
        route = Router()
        self.assertFalse(self.play(engine, "skill:feipan:AI1", route))
        self.assertEqual(self.lines(engine, mark), [])
        self.assertFalse([a for a in engine.available_actions("P1") if "feipan" in a.action_id])
