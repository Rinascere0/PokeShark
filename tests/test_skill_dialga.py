"""The skills of 帝牙卢卡 (dialga): 时光, 回溯, and the legendary 时律."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, Router, SkillCase, drive, run, said

SINNOH = ("dialga", "palkia", "caocao", "caocao", "caocao")


class ShiguangTests(SkillCase):
    def test_the_judgment_turns_to_the_preparation(self) -> None:
        engine = self.scene(SINNOH)
        self.it_is_the_turn_of(engine, "AI1")
        run(engine, Router({"shiguang": "yes", "huisu": "pass"}))
        self.assertTrue(said(engine, "发动时光，改为执行准备阶段"))

    def test_the_play_turns_to_the_draw_after_the_draw_was_skipped(self) -> None:
        engine = self.scene(SINNOH)
        vig = self.hp(engine, "P1")
        self.harm(engine, "AI1", "P1", 2, Router({"huisu": "yes"}), kind=DamageKind.SKILL)
        self.assertEqual(self.hp(engine, "P1"), vig - 1)
        before = self.hand_count(engine, "P1")

        def answer(r) -> str:
            return "yes" if "摸牌阶段" in r.message else "pass"

        mark = len(self.texts(engine))
        drive(engine, engine._turn_phases(engine._player("P1")), Router({"shiguang": answer}))
        self.told(engine, mark, "发动回溯，跳过摸牌阶段", "发动时光，改为执行摸牌阶段")
        self.assertEqual(self.hand_count(engine, "P1"), before + 2)


class HuisuTests(SkillCase):
    def test_the_blow_is_one_less_and_the_draw_is_skipped(self) -> None:
        engine = self.scene(SINNOH)
        before = self.hand_count(engine, "P1")
        vig = self.hp(engine, "P1")
        self.harm(engine, "AI1", "P1", 2, Router({"huisu": "yes"}), kind=DamageKind.SKILL)
        self.assertEqual(self.hp(engine, "P1"), vig - 1)
        self.told(engine, 0, "帝牙卢卡发动回溯，令此伤害-1，下个摸牌阶段跳过")   # the effect says the skill's name (2026-12-27)
        mark = len(self.texts(engine))
        drive(engine, engine._turn_phases(engine._player("P1")), Router({"shiguang": "pass"}))
        self.told(engine, mark, "发动回溯，跳过摸牌阶段")
        self.assertEqual(self.hand_count(engine, "P1"), before)


class ShilvTests(SkillCase):
    def test_the_ending_sinnoh_seat_pays_and_the_holder_draws_both(self) -> None:
        engine = self.scene(SINNOH)
        engine.designate_leader("P1")            # 帝牙卢卡 holds 时律
        self.clear_hand(engine, "AI1")
        paid = self.give(engine, "AI1", "tao")[0]
        mine = self.hand_count(engine, "P1")
        theirs = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        labels = []

        def choose(request) -> str:
            labels.extend(item.label for item in request.options)
            return "draw"

        self.fired(engine, "turn_ended", "AI1", Router({
            "ask:shilv:pay": "first",
            "shilv:choose": choose,
        }))
        self.told(engine, mark, "发动时律")
        self.assertEqual(labels, ["帕路奇亚执行一个额外出牌阶段", "你与其各摸一张牌"])   # never the draft's ① and ②
        self.assertNotIn(paid, self.cards(engine, "AI1"))
        self.assertEqual(self.hand_count(engine, "P1"), mine + 1)
        self.assertEqual(self.hand_count(engine, "AI1"), theirs)   # paid one, drew one
