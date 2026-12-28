"""The skills of 超梦 (mewtwo): 击破, 威压, and the legendary 逆袭."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("mewtwo", "caocao")
KANTO = ("mewtwo", "mew", "caocao", "caocao", "caocao")


class JipoTests(SkillCase):
    def test_the_answer_of_the_same_category_answers_and_knocks_the_window_of_weiya(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")                       # 曹操 answers with what it holds: only the 桃
        tao = self.give(engine, "P1", "tao")[0]              # 桃: the card shown and thrown away
        theirs = self.give(engine, "AI1", "tao")[0]
        mark = len(self.texts(engine))
        self.acted(engine, "skill:jipo", Router({
            "jipo:card": lambda r: option(r, value=tao),
            "jipo:seat": lambda r: option(r, value="AI1"),
            "ask:jipo:answer": lambda r: option(r, category="discard"),
            "ask:weiya:pay": lambda r: option(r, category="discard"),
        }))
        self.told(engine, mark, "展示并弃置【桃】", "弃置【桃】响应")
        self.assertEqual(self.hp(engine, "AI1"), 4)

    def test_the_answer_of_nothing_takes_one_damage(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:jipo", Router({
            "jipo:card": lambda r: option(r, value=self.cards(engine, "P1")[0]),
            "jipo:seat": lambda r: option(r, value="AI1"),
        }))
        self.told(engine, mark, "受到超梦造成的1点技能伤害")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of 盖欧卡's 根源 of the same shape)."""
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")
        tao = self.give(engine, "P1", "tao")[0]
        self.acted(engine, "skill:jipo", Router({
            "jipo:card": lambda r: option(r, value=tao),
            "jipo:seat": lambda r: option(r, value="AI1"),
        }))
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:jipo")])


class WeiyaTests(SkillCase):
    def test_the_window_of_a_dodged_sha_asks_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({
            "sha_target": lambda r: option(r, value="AI1"),
            "flash": lambda r: option(r, value=shan),
            "ask:weiya:pay": PASS,
        })
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "发动威压")


class NixiTests(SkillCase):
    def test_the_legendary_needs_the_leading(self) -> None:
        engine = self.scene(KANTO)
        self.assertFalse(engine.leads("P1"))
        engine.designate_leader("P1")
        self.assertTrue(engine.leads("P1"))
        self.assertEqual(engine.legendary_skills("P1"), ("nixi",))

    def test_it_hears_a_blow_to_another_kanto_seat_and_answers_with_a_deemed_sha(self) -> None:
        engine = self.scene(KANTO)
        engine.designate_leader("P1")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({
            "ask:nixi:give": lambda r: option(r, value=self.cards(engine, "AI1")[0]),
            "nixi": YES,
            "shan": PASS,
        }, default=PASS)
        self.harm(engine, "AI2", "AI1", 1, route, kind=DamageKind.SKILL)
        self.told(engine, mark, "发动逆袭", "视为使用【杀】")
