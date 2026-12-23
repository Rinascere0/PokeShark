"""The skills of 象牙猪 (mamoswine): 冰砾 and 厚脂, over the armour the draft gives him."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("mamoswine", "caocao")
THREE = ("mamoswine", "caocao", "guanyu")


class BingliTests(SkillCase):
    def test_at_another_turn_start_the_armour_bursts_as_damage(self) -> None:
        engine = self.scene(DUEL)
        engine._player("P1").armour = 3
        engine._player("AI1").hp = 2
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")                           # the dying seat's own rescue asks first
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"bingli": "yes"})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "bingli"), ("AI1", "rescue")])
        self.assertEqual(self.lines(engine, mark), [
            "象牙猪的护甲变为0。",
            "象牙猪发动冰砾，冰砾：移除全部护甲（3点），对曹操造成3点伤害。",
            "曹操受到象牙猪造成的3点技能伤害，体力降至-1。",
            "曹操阵亡，身份公开。",
            "对局结束：玩家阵营胜利。",
        ])
        self.assertEqual(engine.armour_points("P1"), 0)
        self.assertTrue(engine.flag("P1", "bingli_used"))

    def test_the_kill_of_the_burst_resets_the_skill_and_it_is_offered_again(self) -> None:
        engine = self.scene(THREE, seed=20261207)
        engine._player("P1").armour = 1
        engine._player("AI1").hp = 1
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router({"bingli": "yes"}))
        self.told(engine, mark, "象牙猪发动冰砾，冰砾：移除全部护甲（1点），对曹操造成1点伤害。",
                  "曹操阵亡，身份公开。", "象牙猪发动冰砾，冰砾重置。")
        self.assertIsNone(engine.flag("P1", "bingli_used"))
        engine._player("P1").armour = 1
        self.it_is_the_turn_of(engine, "AI2")
        mark = len(self.texts(engine))
        route = Router({"bingli": "yes"})
        self.fired(engine, "turn_started", "AI2", route)
        self.assertEqual(self.asked(route), [("P1", "bingli")])
        self.assertIn("象牙猪发动冰砾，冰砾：移除全部护甲（1点），对关羽造成1点伤害。", self.lines(engine, mark))

    def test_the_burst_without_a_kill_stays_used(self) -> None:
        engine = self.scene(DUEL)
        engine._player("P1").armour = 1
        self.it_is_the_turn_of(engine, "AI1")
        self.fired(engine, "turn_started", "AI1", Router({"bingli": "yes"}))
        self.assertTrue(engine.flag("P1", "bingli_used"))
        mark = len(self.texts(engine))
        route = Router({"bingli": "yes"})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])

    def test_saying_no_keeps_the_armour_and_the_skill(self) -> None:
        engine = self.scene(DUEL)
        engine._player("P1").armour = 2
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"bingli": "pass"})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "bingli")])
        self.assertEqual(self.lines(engine, mark), [])
        self.assertEqual(engine.armour_points("P1"), 2)
        self.assertIsNone(engine.flag("P1", "bingli_used"))

    def test_without_armour_it_is_not_asked(self) -> None:
        engine = self.scene(DUEL)
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"bingli": "yes"})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])


class HouzhiTests(SkillCase):
    def test_an_untouched_yang_turn_gains_one_and_switches(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [
            "象牙猪的护甲变为1。",
            "象牙猪发动厚脂，厚脂（阳）：自上个结束阶段以来未成为【杀】的目标，获得1点护甲。",
        ])
        self.assertEqual(engine.armour_points("P1"), 1)
        self.assertEqual(engine.flag("P1", "toggle:houzhi"), "yin")

    def test_each_side_watches_its_own_kind_of_target(self) -> None:
        """One scene a row: the window of ``since_end`` only closes with a real end phase, and each row needs
        a fresh one."""

        def turn_with(kind: str | None) -> tuple[list[str], int, str | None]:
            engine = self.scene(DUEL)
            self.it_is_the_turn_of(engine, "AI1")
            if kind:
                self.fired(engine, "card_targeted", "AI1", Router(), source="AI1", target="P1", kind=kind)
            mark = len(self.texts(engine))
            self.fired(engine, "turn_ended", "P1", Router())
            return (self.lines(engine, mark), engine.armour_points("P1"), engine.flag("P1", "toggle:houzhi"))

        # yang: marked by a sha, the turn gains nothing and the toggle stands
        self.assertEqual(turn_with("sha"), ([], 0, None))
        # yang: a duel is not what yang watches -- the armour is gained and the toggle switches
        self.assertEqual(turn_with("duel"), ([
            "象牙猪的护甲变为1。",
            "象牙猪发动厚脂，厚脂（阳）：自上个结束阶段以来未成为【杀】的目标，获得1点护甲。",
        ], 1, "yin"))

        def yin_turn_with(kind: str | None) -> tuple[list[str], int, str | None]:
            engine = self.scene(DUEL)
            self.fired(engine, "turn_ended", "P1", Router())           # the yang turn: it gains and switches
            engine._player("P1").armour = 0
            self.it_is_the_turn_of(engine, "AI1")
            if kind:
                self.fired(engine, "card_targeted", "AI1", Router(), source="AI1", target="P1", kind=kind)
            mark = len(self.texts(engine))
            self.fired(engine, "turn_ended", "P1", Router())
            return (self.lines(engine, mark), engine.armour_points("P1"), engine.flag("P1", "toggle:houzhi"))

        # yin: a sha is not what yin watches either -- the armour is gained and the toggle switches back
        self.assertEqual(yin_turn_with("sha"), ([
            "象牙猪的护甲变为1。",
            "象牙猪发动厚脂，厚脂（阴）：自上个结束阶段以来未成为其他伤害牌的目标，获得1点护甲。",
        ], 1, "yang"))
        # yin: a duel is what yin watches -- nothing comes and the toggle stands
        self.assertEqual(yin_turn_with("duel"), ([], 0, "yin"))

    def test_a_damage_card_stands_in_the_yin_way_but_not_in_the_yang_way(self) -> None:
        engine = self.scene(DUEL)
        self.fired(engine, "turn_ended", "P1", Router())               # yang gained; the yin turn is next
        engine._player("P1").armour = 0
        self.it_is_the_turn_of(engine, "AI1")
        self.fired(engine, "card_targeted", "AI1", Router(), source="AI1", target="P1", kind="duel")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router())
        self.assertEqual(self.lines(engine, mark), [])
        self.assertEqual((engine.armour_points("P1"), engine.flag("P1", "toggle:houzhi")), (0, "yin"))

    def test_the_mark_of_an_end_phase_does_not_reach_the_next_one(self) -> None:
        engine = self.scene(DUEL)
        self.it_is_the_turn_of(engine, "AI1")
        self.fired(engine, "card_targeted", "AI1", Router(), source="AI1", target="P1", kind="sha")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router())               # the mark stands within the window
        self.assertEqual(self.lines(engine, mark), [])
        self.finish_turn(engine, Router())                             # a real end phase: the window closes
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router())               # still yang, the old mark gone: it gains
        self.assertEqual(self.lines(engine, mark), [
            "象牙猪的护甲变为1。",
            "象牙猪发动厚脂，厚脂（阳）：自上个结束阶段以来未成为【杀】的目标，获得1点护甲。",
        ])
