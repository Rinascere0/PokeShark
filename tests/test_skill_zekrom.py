"""The skills of 捷克罗姆 (zekrom): the mission 理想, 雷击, and the legendary 信念."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, option

UNOVA = ("zekrom", "caocao", "caocao", "caocao", "reshiram")        # 莱希拉姆 sits out of reach, at AI4
MARKS = "lixiang_marks"


def kill_of(engine, card_id: str) -> list[str]:
    """The actions that play ``card_id`` as a 杀 of its own."""
    named = card_id.removeprefix("card:")
    return [item.action_id for item in engine.available_actions("P1") if item.action_id.startswith(f"play:kill:card:{named}")]


class LixiangTests(SkillCase):
    def test_the_preparation_fills_the_hand_and_gains_the_marks(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "tao")           # one of four: three short of the cap
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"lixiang": YES}))
        self.told(engine, mark, "获得3个“梦”标记")
        self.assertEqual(self.hand_count(engine, "P1"), 4)
        self.assertEqual(engine.flag("P1", MARKS), 3)

    def test_a_card_used_spends_one_mark(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.fired(engine, "preparation", "P1", Router({"lixiang": YES}))
        self.assertEqual(engine.flag("P1", MARKS), 4)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:kill", Router({})))
        self.told(engine, mark, "弃置一个“梦”标记（余3个）：使用牌", "弃置一个“梦”标记（余2个）：造成伤害")
        self.assertEqual(engine.flag("P1", MARKS), 2)

    def test_a_blow_dealt_spends_one_mark(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.fired(engine, "preparation", "P1", Router({"lixiang": YES}))
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, None)
        self.told(engine, mark, "弃置一个“梦”标记（余3个）：造成伤害")

    def test_marks_left_at_the_end_lose_the_skill(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.fired(engine, "preparation", "P1", Router({"lixiang": YES}))
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1")
        self.told(engine, mark, "回合结束仍有4个“梦”标记，失去【理想】")
        self.assertNotIn("lixiang", engine.skills_of("P1"))
        self.assertFalse(engine.flag("P1", MARKS))


class LeijiTests(SkillCase):
    def test_a_black_card_is_a_thunder_kill_that_counts(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        plain = self.give(engine, "P1", "sha")[0]
        self.assertTrue(kill_of(engine, plain))
        mark = len(self.texts(engine))
        self.acted(engine, "skill:leiji", Router({"leiji:card": lambda r: option(r, value=black)}))
        self.told(engine, mark, "发动雷击", "1点雷属性杀伤害")
        self.assertEqual(kill_of(engine, plain), [])         # the one 杀 of the phase is spent

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of 盖欧卡's 根源 of the same shape)."""
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.acted(engine, "skill:leiji", Router({"leiji:card": lambda r: option(r, value=black)}))
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:leiji")])

    def test_activated_the_kill_does_not_count(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "P1")
        self.fired(engine, "preparation", "P1", Router({"lixiang": YES}))
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        plain = self.give(engine, "P1", "sha")[0]
        self.acted(engine, "skill:leiji", Router({"leiji:card": lambda r: option(r, value=black)}))
        self.assertTrue(kill_of(engine, plain))              # not counted: the phase's 杀 is still to play


class XinianTests(SkillCase):
    def test_the_task_taken_and_done_draws_both(self) -> None:
        engine = self.scene(("reshiram", "caocao", "caocao", "caocao", "zekrom"))
        engine.designate_leader("AI4")          # 捷克罗姆 at AI4 holds 信念
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "dismantle")
        self.give(engine, "AI1", "shan")
        theirs = self.hand_count(engine, "AI4")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "P1", Router({"ask:xinian:task": "task_use"}))
        self.told(engine, mark, "接受任务：本回合使用一张牌")
        self.assertTrue(self.play(engine, "play:dismantle", Router({})))
        self.told(engine, mark, "完成了任务：使用一张牌")
        self.fired(engine, "turn_ended", "P1")
        self.told(engine, mark, "于回合结束完成了任务，各摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), 1)   # the trick spent, one drawn
        self.assertEqual(self.hand_count(engine, "AI4"), theirs + 1)
        self.assertEqual(engine.times_used("AI4", "xinian", "round"), 1)

    def test_a_task_not_done_draws_nothing(self) -> None:
        engine = self.scene(("reshiram", "caocao", "caocao", "caocao", "zekrom"))
        engine.designate_leader("AI4")
        mine, theirs = self.hand_count(engine, "P1"), self.hand_count(engine, "AI4")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "P1", Router({"ask:xinian:task": "task_damage"}))
        self.fired(engine, "turn_ended", "P1")
        self.assertEqual([line for line in self.lines(engine, mark) if "信念" in line], [
            "莱希拉姆发动信念，接受任务：本回合造成伤害。"])
        self.assertEqual((self.hand_count(engine, "P1"), self.hand_count(engine, "AI4")), (mine, theirs))
