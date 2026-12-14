"""The skills of 恰雷姆 (medicham): 冥想 and 切换姿态 -- the stance of the design draft v0.6.3 (docs/HERO_DESIGN.md
34): 攻势 and 守势 instead of the turned card of the first draft.

Every value is what a probe printed (/tmp/medicham_probe*.py), never what was reasoned."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("medicham", "caocao")


class MingxiangTests(SkillCase):
    def test_the_game_starts_in_the_attack_stance_and_it_shows_on_the_plate(self) -> None:
        engine = self.scene(DUEL)
        self.assertEqual(engine._player("P1").flags.get("states"), ["gongshi"])
        self.assertEqual(engine.flag("P1", "medicham_stance") or "attack", "attack")

    def test_the_first_kill_of_the_attack_stance_deals_one_more_then_the_stance_switches(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(engine._player("P1").flags.get("states"), ["shoushi"])
        self.acted(engine, "play:kill")                         # 守势 now: the next 杀 is an ordinary one
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.told(engine, mark, "曹操受到恰雷姆造成的2点杀伤害，体力降至2。", "恰雷姆发动冥想，切换为守势。",
                   "曹操受到恰雷姆造成的1点杀伤害，体力降至1。")

    def test_in_the_defence_stance_the_first_hit_is_brought_to_nothing_and_the_second_is_whole(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")                          # something to switch with
        self.acted(engine, "skill:zhuanshi")            # into 守势, the probed way
        self.clear_hand(engine, "AI1")
        self.equip(engine, "AI1", "crossbow")
        self.give(engine, "AI1", "sha", "sha")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 4)              # 1 - 1 is nothing: the hit is prevented
        self.acted(engine, "play:kill", seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 3)              # the slot was spent: the second hit is whole
        self.told(engine, mark, "对恰雷姆的伤害被防止。", "恰雷姆受到曹操造成的1点杀伤害，体力降至3。",
                   "恰雷姆发动冥想，切换为攻势。")
        self.assertEqual(engine._player("P1").flags.get("states"), ["gongshi"])

    def test_only_the_first_damage_of_a_turn_switches_the_stance(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha", "sha", "sha")
        self.acted(engine, "play:kill")
        self.acted(engine, "play:kill")
        self.acted(engine, "play:kill")
        self.assertEqual(self.said(engine, "恰雷姆发动冥想，切换为"), 1)
        self.assertEqual(engine._player("P1").flags.get("states"), ["shoushi"])


class SwitchTests(SkillCase):
    def test_a_discarded_card_switches_the_stance_once_a_phase(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:zhuanshi")
        self.assertEqual(engine._player("P1").flags.get("states"), ["shoushi"])
        self.told(engine, mark, "恰雷姆发动切换姿态，弃置【桃】。", "恰雷姆发动切换姿态，切换为守势。")
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual([item for item in engine.available_actions("P1")
                          if item.action_id.startswith("skill:zhuanshi")], [])   # once a phase
