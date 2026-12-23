"""The skills of 凤王 (hooh): 圣火, the limited 涅槃, and the legendary 虹羽."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("hooh", "caocao")
JOHTO = ("hooh", "lugia", "caocao", "caocao", "caocao")


class ShenghuoTests(SkillCase):
    def test_the_sha_becomes_fire_and_a_hit_heals(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        self.harm(engine, "AI1", "P1", 1, None, kind=DamageKind.SKILL)   # wounded: the hit will heal
        mark = len(self.texts(engine))
        route = Router({
            "sha_target": lambda r: option(r, value="AI1"),
            "shenghuo": YES,
            "shan": PASS,
        })
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "此【杀】改为火【杀】", "回复1点体力")
        self.assertEqual(self.hp(engine, "P1"), 4)

    def test_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        route = Router({
            "sha_target": lambda r: option(r, value="AI1"),
            "shenghuo": YES,
            "shan": PASS,
        })
        self.assertTrue(self.play(engine, "play:kill", route))
        asked = [kind for _, kind in self.asked(route)]
        self.assertEqual(asked.count("shenghuo"), 1)


class NiepanTests(SkillCase):
    def test_the_limited_comes_back_at_two_with_two_cards(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "tao", "tao")
        route = Router({"niepan": YES})
        dealt = len(self.cards(engine, "P1"))
        self.harm(engine, "AI1", "P1", 4, route, kind=DamageKind.SKILL)
        self.told(engine, 0, "发动涅槃", "体力回复至2点")
        self.assertEqual((self.hp(engine, "P1"), len(self.cards(engine, "P1"))), (2, 2))
        self.assertEqual(self.lines(engine, 0)[2], f"凤王发动涅槃，弃置{dealt}张牌。")
        self.assertTrue(engine.spent("P1", "niepan"))

    def test_spent_it_is_not_asked_again(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 4, Router({"niepan": YES}), kind=DamageKind.SKILL)
        route = Router()
        self.harm(engine, "AI1", "P1", 4, route, kind=DamageKind.SKILL)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "niepan"], [])
        self.assertFalse(engine._player("P1").alive)


class HongyuTests(SkillCase):
    def test_the_legendary_saves_another_johto_seat_at_one(self) -> None:
        engine = self.scene(JOHTO)
        engine.designate_leader("P1")
        self.harm(engine, "AI1", "P1", 1, None, kind=DamageKind.SKILL)   # the cost needs a vigour to lose
        self.harm(engine, "AI2", "AI1", 1, None, kind=DamageKind.SKILL)  # 洛奇亚's 深鳞 is spent on this one
        mark = len(self.texts(engine))
        route = Router({"hongyu": YES})
        self.harm(engine, "AI2", "AI1", 4, route, kind=DamageKind.SKILL)
        self.told(engine, mark, "失去1点体力", "回复至1点")
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 1))
        self.assertTrue(engine.spent("P1", "hongyu"))

    def test_a_seat_of_another_region_is_not_saved(self) -> None:
        engine = self.scene(("hooh", "mew"))                 # 梦幻 is of 关都, not of 城都
        engine.designate_leader("P1")
        self.harm(engine, "AI1", "P1", 1, None, kind=DamageKind.SKILL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 4, Router({"hongyu": YES}), kind=DamageKind.SKILL)
        self.assertFalse(engine._player("P1").alive)
        self.assertEqual([line for line in self.lines(engine, mark) if "虹羽" in line], [])
