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
    def test_a_dodged_damage_card_marks_the_player_and_the_next_one_at_him_cannot_be_answered(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪"), "juji": YES})
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (4, 1))
        self.assertTrue(engine.in_state("AI1", "juji"))                     # the mark is his now, on his plate
        self.assertEqual(engine.flag("P1", "juji_given"), ("AI1",))
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "juji")])
        self.told(engine, mark, "关羽打出或视为打出【闪】。", "刺龙王发动狙击，关羽获得【狙】。")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))    # the 闪 left is not asked for
        self.assertFalse(engine.in_state("AI1", "juji"))                    # spent by the card that named him
        self.told(engine, mark, "刺龙王发动狙击，此牌不可被关羽响应。", "关羽受到刺龙王造成的1点杀伤害，体力降至3。")

    def test_a_mark_waits_for_the_card_that_names_its_holder(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        self.give(engine, "AI3", "shan")
        kill_at(engine, "AI1", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        route = Router({"flash": lambda request: option(request, words="闪")})                # 狙击 is passed where it is not said
        kill_at(engine, "AI3", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI3")), (4, 4))
        self.assertFalse(engine.in_state("AI3", "juji"))                    # declined: no mark
        self.assertEqual(self.asked(route), [("AI3", "flash"), ("P1", "juji")])
        route = Router()
        kill_at(engine, "AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))    # answerable nowhere: the mark was his
        self.assertEqual(self.asked(route), [])                             # the 闪 is not even asked for

    def test_the_mark_is_spent_by_a_duel_of_the_hero_too(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "duel")
        self.give(engine, "AI1", "shan", "sha")
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, words="杀")})
        self.play(engine, "play:duel", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.asked(route), [])                              # its 杀 cannot be played
        self.told(engine, mark, "刺龙王发动狙击，此牌不可被关羽响应。", "关羽不可响应此牌，未能打出【杀】。",
                   "关羽未能打出【杀】，受到刺龙王造成的1点伤害。")

    def test_the_marks_clear_at_the_end_of_the_play_phase(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan", "shan")
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        self.assertTrue(engine.in_state("AI1", "juji"))
        self.fired(engine, "play_ended", "P1", Router())
        self.assertFalse(engine.in_state("AI1", "juji"))                     # the mark was the hero's to give: it goes with the phase
        self.assertEqual(engine.flag("P1", "juji_given"), None)
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 4)                          # answerable again: the 闪 is asked for
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("P1", "juji")])   # and 狙击 may mark him anew
        self.assertEqual(self.lines(engine, mark), ["刺龙王使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽打出或视为打出【闪】。"])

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
        self.assertFalse(engine.in_state("P1", "juji"))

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
