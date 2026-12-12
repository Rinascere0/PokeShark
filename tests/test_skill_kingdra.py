"""The skills of 刺龙王 (kingdra): 狙击 and 轻快."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option, play

FIVE = ("kingdra", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""


def kill_at(engine, seat: str, route: Router) -> bool:
    """The hero uses a 杀 at ``seat`` (the first of its 杀), whatever else it could name."""
    sha = engine.hand("P1")[0]
    return play(engine, f"play:kill:{sha}:{seat}", route)


class JujiTests(SkillCase):
    def test_a_dodged_damage_card_lets_the_next_one_not_be_answered_by_that_player(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪"), "juji": YES})
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (4, 1))
        self.assertEqual(engine.flag("P1", "juji"), "AI1")
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "juji")])
        self.told(engine, mark, "关羽打出或视为打出【闪】。", "刺龙王发动狙击，本阶段使用的下一张伤害牌不可被关羽响应。")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))    # the 闪 left is not asked for
        self.assertEqual(engine.flag("P1", "juji"), None)
        self.told(engine, mark, "刺龙王发动狙击，此牌不可被关羽响应。", "关羽受到刺龙王造成的1点杀伤害，体力降至3。")

    def test_the_next_damage_card_is_the_one_however_it_is_answered_and_whatever_its_target(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "duel")
        self.give(engine, "AI1", "shan", "sha")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        route = Router({"duel_kill": lambda request: option(request, words="杀")})
        self.play(engine, "play:duel", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.asked(route), [])                              # its 杀 cannot be played
        self.told(engine, mark, "刺龙王发动狙击，此牌不可被关羽响应。", "关羽不可响应此牌，未能打出【杀】。",
                   "关羽未能打出【杀】，受到刺龙王造成的1点伤害。")
        engine = self.scene(FIVE)                                             # the next one at another seat: answerable there, and spent
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        self.give(engine, "AI3", "shan")
        kill_at(engine, "AI1", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        kill_at(engine, "AI3", Router({"flash": lambda request: option(request, words="闪")}))
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪")})
        kill_at(engine, "AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI3")), (4, 4))
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "juji")])

    def test_saying_no_and_nothing_outside_its_own_play_phase(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪"), "juji": PASS}))
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪")}))
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertEqual(self.lines(engine, mark), ["刺龙王使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽打出或视为打出【闪】。"])
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "shan")
        self.give(engine, "AI1", "sha")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.play(engine, "play:kill", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "flash")])
        self.assertEqual(engine.flag("P1", "juji"), None)

    def test_a_duel_of_the_hero_that_is_nullified_counts_as_cancelled(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.give(engine, "AI1", "negate")
        route = Router({"nullification": lambda request: option(request, category="negate")})
        self.play(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "nullification"), ("P1", "juji")])


class QingkuaiTests(SkillCase):
    def test_with_no_equipment_any_number_of_kills_reaches_any_seat(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "sha")
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI2", "AI4", "AI3"))   # the seats across too, with a reach of one
        route = Router()
        for _ in range(3):
            self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(engine.times_played_kill("P1"), 3)
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.asked(route), [])

    def test_with_equipment_the_kill_is_one_and_reaches_only_the_neighbours(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.equip(engine, "P1", "renwang_shield")
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI3"))
        self.assertTrue(self.play(engine, "play:kill", Router()))
        self.assertFalse(self.play(engine, "play:kill", Router()))

    def test_granted_by_another_skill_it_acts_the_same(self) -> None:
        engine = self.scene(("beautifly", "guanyu", "zhangfei", "zhaoyun", "lvbu"))   # 轻羽 grants it
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "sha")
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI3"))
        engine.gain("P1", "qingkuai")
        self.assertEqual(engine.kill_targets("P1"), ("AI1", "AI2", "AI4", "AI3"))
        for _ in range(3):
            self.assertTrue(self.play(engine, "play:kill", Router()))
        self.assertEqual(engine.times_played_kill("P1"), 3)
        self.told(engine, 1, "狩猎凤蝶获得【轻快】。")
