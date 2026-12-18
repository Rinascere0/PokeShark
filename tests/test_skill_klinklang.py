"""The skills of 齿轮怪 (klinklang): 换挡 and 飞盘."""

from __future__ import annotations

from pokeshark.engine.state import GamePhase
from tests.skill_case import FIRST, Router, SkillCase, drive, finish_turn

DUEL = ("klinklang", "caocao")


class HuandangTests(SkillCase):
    def preparing(self, engine, route: Router) -> None:
        # the preparation is where a real game fires 换挡 (a scene stands in the play phase)
        engine.state.phase = GamePhase.PREPARATION
        self.fired(engine, "preparation", "P1", route)
        engine.state.phase = GamePhase.PLAY

    def test_the_game_begins_with_two_teeth(self) -> None:
        engine = self.scene(DUEL)
        self.assertEqual((engine.flag("P1", "chi"), engine.in_state("P1", "chi")), (2, True))

    def test_with_two_teeth_the_draw_comes_then_the_extra_play_is_queued(self) -> None:
        engine = self.scene(DUEL)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.preparing(engine, Router({"huandang": "yes"}))
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
            "齿轮怪发动换挡，执行一个额外出牌阶段。",
        ])
        self.assertEqual(engine._extra_plays.get("P1"), 1)
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)

    def test_saying_no_leaves_only_the_draw(self) -> None:
        engine = self.scene(DUEL)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.preparing(engine, Router({"huandang": "pass"}))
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
        self.preparing(engine, Router({"huandang": "yes"}))
        self.assertEqual(self.lines(engine, mark), [
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
        ])
        self.assertEqual(engine.flag("P1", "chi"), 1)

    def test_without_teeth_neither_comes(self) -> None:
        engine = self.scene(DUEL)
        self.play(engine, "skill:feipan:AI1", Router({"feipan:how": "2"}))
        mark = len(self.texts(engine))
        self.preparing(engine, Router({"huandang": "yes"}))
        self.assertEqual(self.lines(engine, mark), [])
        self.assertFalse(engine.in_state("P1", "chi"))


class HuandangTurnTests(SkillCase):
    """The skill in the turn it belongs to: a scene stands in the play phase, so the order of a real turn is
    driven by hand (2026-12-18: until this day the engine dropped the queued extra play -- its guard read the
    play phase only -- and the scene hid the bug by sitting in that very phase)."""

    def test_the_turn_runs_draw_extra_play_judgement_draw_play(self) -> None:
        engine = self.scene(DUEL)
        mark = len(engine.logs)
        drive(engine, engine._start_turn(engine._player("P1")), Router({"huandang": "yes"}))
        self.assertTrue(engine._extra_play_first)                 # the extra play is the person's
        self.assertEqual(engine.state.phase, GamePhase.PLAY)
        finish_turn(engine)                    # the person ends the extra play; the turn's own phases follow
        self.assertFalse(engine._extra_play_first)
        self.assertEqual(engine.state.phase, GamePhase.PLAY)      # the play of the turn itself
        self.assertTrue([item for item in engine.available_actions("P1")])
        self.assertEqual([line.text for line in engine.logs[mark:]], [
            "齿轮怪的回合开始。",
            "齿轮怪发动换挡，【齿】不少于1，摸一张牌。",
            "齿轮怪摸1张牌。",
            "齿轮怪发动换挡，执行一个额外出牌阶段。",
            "齿轮怪执行一个额外的出牌阶段。",
            "齿轮怪摸了2张牌。",                                  # the turn's own draw, after the extra play
        ])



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
