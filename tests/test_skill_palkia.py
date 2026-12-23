"""The skills of 帕路奇亚 (palkia): 裂空 and 亚空."""

from __future__ import annotations

from tests.skill_case import PASS, Router, SkillCase, option

SINNOH = ("palkia", "dialga", "caocao", "caocao", "caocao")


class LiekongTests(SkillCase):
    def test_the_marked_seats_stand_one_away_until_the_next_turn(self) -> None:
        engine = self.scene(SINNOH)
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({
            "liekong:mark": lambda r: (option(r, value="AI3"),),
        }))
        self.told(engine, mark, "的距离视为1")
        self.assertEqual(engine.distance("P1", "AI3"), 1)

    def test_a_kill_at_the_marked_seat_draws_one(self) -> None:
        engine = self.scene(SINNOH)
        self.fired(engine, "preparation", "P1", Router({
            "liekong:mark": lambda r: (option(r, value="AI1"),),
        }))
        self.give(engine, "P1", "sha")
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:kill", Router({
            "sha_target": lambda r: option(r, value="AI1"),
            "flash": PASS,
            "yakong:card": PASS,                # the holder's own 杀 may be turned aside too: declined
        })))
        self.told(engine, mark, "指定其为唯一目标，摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), before)   # the 杀 spent, the skill drew one


class YakongTests(SkillCase):
    def test_the_blow_moves_to_another_seat_one_away(self) -> None:
        engine = self.scene(SINNOH)
        given = self.give(engine, "P1", "tao")[0]
        self.clear_hand(engine, "AI2")
        self.give(engine, "AI2", "sha")
        mark = len(self.texts(engine))
        self.fired(engine, "card_targeted", "AI2", Router({
            "yakong:card": lambda r: option(r, value=given),
            "yakong:seat": lambda r: option(r, value="AI3"),
        }), kind="sha", source="AI2", target="AI1")
        self.told(engine, mark, "将目标转移至")
        self.assertEqual(engine.times_used("P1", "yakong", "round"), 1)
        self.assertNotIn(given, self.cards(engine, "P1"))

    def test_moved_to_itself_the_skill_was_never_used(self) -> None:
        engine = self.scene(SINNOH)
        engine.designate_leader("P1")
        given = self.give(engine, "P1", "tao")[0]
        self.clear_hand(engine, "AI2")
        self.give(engine, "AI2", "sha")
        mark = len(self.texts(engine))
        self.fired(engine, "card_targeted", "AI2", Router({
            "yakong:card": lambda r: option(r, value=given),
            "yakong:seat": lambda r: option(r, value="P1"),
        }), kind="sha", source="AI2", target="AI1")
        self.told(engine, mark, "此技能视为没有发动过")
        self.assertEqual(engine.times_used("P1", "yakong", "round"), 0)
