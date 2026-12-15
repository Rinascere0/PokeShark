"""The skill of 猫鼬斩 (zangoose): 撕裂."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, Router, SkillCase, option

DUEL = ("zangoose", "caocao")


class SilieTests(SkillCase):
    def cut(self, engine, card_id: str, *, declined: bool = False) -> Router:
        route = Router({"silie": PASS} if declined else {"silie": "yes", "silie:cut": lambda r: option(r, value=card_id)})
        self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
        return route

    def test_a_sha_damage_cuts_one_card_of_the_target(self) -> None:
        engine = self.scene(DUEL)
        tao = self.give(engine, "AI1", "tao")[0]
        mark = len(self.texts(engine))
        route = self.cut(engine, tao)
        self.assertEqual(self.asked(route), [("P1", "silie"), ("P1", "silie:cut")])
        self.assertEqual(self.lines(engine, mark), [
            "曹操受到猫鼬斩造成的1点杀伤害，体力降至3。",
            "猫鼬斩发动撕裂，【桃】（hearts:3）获得【切裂】。",
        ])
        self.assertEqual(engine.flag("AI1", "cut_card"), tao)

    def test_an_equipment_card_can_be_the_cut_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")
        crossbow = self.equip(engine, "AI1", "crossbow")[0]
        mark = len(self.texts(engine))
        self.cut(engine, crossbow)
        self.assertEqual(self.lines(engine, mark), [
            "曹操受到猫鼬斩造成的1点杀伤害，体力降至3。",
            "猫鼬斩发动撕裂，【诸葛连弩】（clubs:A）获得【切裂】。",
        ])
        self.assertEqual(engine.flag("AI1", "cut_card"), crossbow)

    def test_a_second_cut_on_the_same_holder_is_not_asked(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        first = self.cut(engine, self.cards(engine, "AI1")[0])
        self.assertEqual([kind for _, kind in self.asked(first)], ["silie", "silie:cut"])
        mark = len(self.texts(engine))
        second = Router()
        self.harm(engine, "P1", "AI1", 1, second, kind=DamageKind.KILL)
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点杀伤害，体力降至2。"])
        self.assertEqual(self.asked(second), [])

    def test_a_skill_damage_is_no_sha(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"silie": "yes"})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点技能伤害，体力降至3。"])
        self.assertEqual(self.asked(route), [])
        self.assertFalse(engine.flag("AI1", "cut_card"))

    def test_saying_no_cuts_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = self.cut(engine, self.cards(engine, "AI1")[0], declined=True)
        self.assertEqual(self.asked(route), [("P1", "silie")])
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点杀伤害，体力降至3。"])
        self.assertFalse(engine.flag("AI1", "cut_card"))
