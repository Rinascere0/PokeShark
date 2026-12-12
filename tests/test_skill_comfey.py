"""The skills of 花疗环环 (comfey): 妖吻."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("comfey", "caocao")


def yaowen(choice: str, give=None) -> Router:
    answers = {"yaowen": YES, "ask:yaowen:choose": choice}
    return Router(answers if give is None else {**answers, "ask:yaowen:give": give})


class YaowenTests(SkillCase):
    def test_the_target_may_hand_over_a_hand_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = yaowen("give", lambda request: option(request, words="桃"))
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if "yaowen" in kind],
                         ["yaowen", "ask:yaowen:choose", "ask:yaowen:give"])
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["tao"], ["shan"]))
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 3))     # nothing recovered
        self.told(engine, mark, "曹操受到花疗环环造成的1点杀伤害")

    def test_or_the_target_may_let_the_hero_recover_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = yaowen("heal")
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if "yaowen" in kind], ["yaowen", "ask:yaowen:choose"])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "AI1")), (3, ["tao", "shan"]))
        self.told(engine, mark, "曹操受到花疗环环造成的1点杀伤害", "花疗环环回复1点体力，当前3/4")

    def test_it_is_asked_once_for_every_point_of_the_damage(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.clear_hand(engine, "AI1")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = yaowen("heal")
        self.harm(engine, "P1", "AI1", 2, route)
        self.assertEqual(self.asked(route), [("P1", "yaowen"), ("AI1", "ask:yaowen:choose")] * 2)
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 2))
        self.told(engine, mark, "曹操受到花疗环环造成的2点技能伤害", "花疗环环回复1点体力，当前3/4",
                  "花疗环环回复1点体力，当前4/4")

    def test_nothing_happens_when_it_says_no(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"yaowen": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if "yaowen" in kind], ["yaowen"])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "AI1")), (2, ["tao", "shan"]))
        self.assertEqual([line for line in self.lines(engine, mark) if "妖吻" in line or "回复" in line], [])

    def test_the_card_handed_over_may_be_an_equipment_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.equip(engine, "AI1", "crossbow")
        engine._player("P1").hp = 2
        route = yaowen("give")
        self.acted(engine, "play:kill", route)
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1", equipment=True)), (["crossbow"], []))
