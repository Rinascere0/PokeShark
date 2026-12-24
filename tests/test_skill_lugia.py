"""The skills of 洛奇亚 (lugia): 深鳞, 气旋, and the legendary 海神."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("lugia", "caocao")


class ShenlinTests(SkillCase):
    def test_unwounded_the_first_blow_of_the_round_is_one_less(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        self.told(engine, mark, "受到曹操造成的1点技能伤害")
        self.assertEqual(self.hp(engine, "P1"), 3)

    def test_once_a_round_the_second_blow_lands_whole(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        self.assertEqual(self.hp(engine, "P1"), 1)


class QixuanTests(SkillCase):
    def test_a_black_card_is_an_uncounted_sha_at_two(self) -> None:
        # two seats are named with the click (the button names them all; no ask for seats more)
        from dataclasses import replace

        from tests.test_stage2_rules import submit

        engine = self.scene(("lugia", "caocao", "caocao"))
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        intent = next(item.intent for item in engine.available_actions("P1")
                      if item.action_id.startswith("skill:qixuan"))
        submit(engine, replace(intent, target_ids=("AI1", "AI2"), named_targets=True), Router({
            "qixuan:card": lambda r: option(r, value=black),
            "shan": PASS,
        }))
        self.told(engine, mark, "视为对2名角色使用【杀】")

    def test_where_shenlin_fired_the_round_it_draws_after(self) -> None:
        engine = self.scene(DUEL)
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        # the first blow of the round: 深鳞 lowers it and is spent
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        mark = len(self.texts(engine))
        self.acted(engine, "skill:qixuan", Router({
            "qixuan:card": lambda r: option(r, value=black),
            "qixuan:seat": lambda r: ("target:AI1",),
            "shan": PASS,
        }))
        self.told(engine, mark, "摸1张牌")


class HaishenTests(SkillCase):
    def test_the_legendary_lowers_another_johto_seat_s_blow_by_a_card(self) -> None:
        engine = self.scene(("lugia", "hooh", "caocao", "caocao", "caocao"))
        engine.designate_leader("P1")
        paid = self.give(engine, "P1", "tao")[0]
        mark = len(self.texts(engine))
        route = Router({
            "haishen": YES,
            "haishen:pay": lambda r: option(r, value=paid),
        })
        self.harm(engine, "AI2", "AI1", 2, route, kind=DamageKind.SKILL)
        self.told(engine, mark, "受到的伤害-1")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_brought_to_nothing_the_seat_draws(self) -> None:
        engine = self.scene(("lugia", "hooh", "caocao", "caocao", "caocao"))
        engine.designate_leader("P1")
        paid = self.give(engine, "P1", "tao")[0]
        before = len(self.cards(engine, "AI1"))
        route = Router({
            "haishen": YES,
            "haishen:pay": lambda r: option(r, value=paid),
        })
        self.harm(engine, "AI2", "AI1", 1, route, kind=DamageKind.SKILL)
        self.assertEqual(len(self.cards(engine, "AI1")), before + 1)
        self.assertEqual(self.hp(engine, "AI1"), 4)
