"""The skills of 雪米 (shaymin): 辉光, the judged gift or blow; 感恩, the mission that settles one way."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase, find, play, put_top

FIVE = ("shaymin", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 receives, 张飞 takes the second blow."""


def blow(engine, suit: str, kind: str = "sha", target: str = "AI1") -> None:
    """辉光 judging the card laid on top of the draw pile, 绽放 at ``target``."""
    put_top(engine, find(engine, kind, suit))
    play(engine, "skill:huiguang", Router({"huiguang:what": "zhankai",
                                           "huiguang:target": f"target:{target}"}))


def nourish(engine, target: str = "AI1") -> None:
    """辉光 judging the card laid on top, 滋养 at ``target``."""
    play(engine, "skill:huiguang", Router({"huiguang:what": "ziyang",
                                           "huiguang:target": f"target:{target}"}))


class HuiguangTests(SkillCase):
    def test_the_nourish_draws_and_a_red_judgement_gives_the_card(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        put_top(engine, find(engine, "tao", "hearts"))
        mark = len(self.texts(engine))
        nourish(engine)
        self.assertEqual((self.hand_count(engine, "AI1"), engine.times_used("P1", "huiguang:cards", "game")),
                         (2, 2))
        self.told(engine, mark, "雪米进行辉光判定，翻开【桃】（hearts:4）。", "关羽摸1张牌。",
                  "雪米发动辉光，辉光：判定为红色，关羽获得判定牌。")

    def test_the_hearts_appendage_heals_one_after_the_mission_failed(self) -> None:
        engine = self.scene(FIVE)
        self.harm(engine, "P1", "AI1", 2, Router())
        engine.set_flag("P1", "ganen_heal", True)
        put_top(engine, find(engine, "tao", "hearts"))
        mark = len(self.texts(engine))
        nourish(engine)
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1"),
                          engine.times_used("P1", "huiguang:cards", "game")), (3, 6, 2))
        self.told(engine, mark, "雪米进行辉光判定，翻开【桃】（hearts:4）。", "关羽摸1张牌。",
                  "雪米发动辉光，辉光：判定为红色，关羽获得判定牌。",
                  "雪米发动辉光，辉光：判定为红桃，关羽回复1点体力。", "关羽回复1点体力，当前3/4。")

    def test_without_the_failure_nothing_heals(self) -> None:
        engine = self.scene(FIVE)
        self.harm(engine, "P1", "AI1", 2, Router())
        put_top(engine, find(engine, "tao", "hearts"))
        mark = len(self.texts(engine))
        nourish(engine)
        self.assertEqual((self.hp(engine, "AI1"), self.lines(engine, mark)),
                         (2, ["雪米进行辉光判定，翻开【桃】（hearts:4）。", "关羽摸1张牌。",
                              "雪米发动辉光，辉光：判定为红色，关羽获得判定牌。"]))

    def test_the_bloom_strikes_once_on_black_and_counts_the_damage(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        put_top(engine, find(engine, "sha", "spades"))
        mark = len(self.texts(engine))
        blow(engine, "spades")
        self.assertEqual((self.hp(engine, "AI1"), engine.times_used("P1", "huiguang:damage", "game")), (3, 1))
        self.told(engine, mark, "雪米进行辉光判定，翻开【杀】（spades:8）。",
                  "雪米发动辉光，辉光：视为对关羽使用1张【杀】。", "雪米发动辉光，视为使用【杀】对关羽。",
                  "【杀】已锁定关羽为实际目标。", "关羽受到雪米造成的1点杀伤害，体力降至3。")
        self.assertEqual([item for item in self.action_ids(engine) if "huiguang" in item], [])  # once a play phase

    def test_a_red_judgement_before_the_mission_strikes_nothing(self) -> None:
        engine = self.scene(FIVE)
        put_top(engine, find(engine, "tao", "diamonds"))
        mark = len(self.texts(engine))
        blow(engine, "diamonds", kind="tao")
        self.assertEqual((self.hp(engine, "AI1"), engine.times_used("P1", "huiguang:damage", "game"),
                          self.lines(engine, mark)), (4, 0, ["雪米进行辉光判定，翻开【桃】（diamonds:Q）。"]))

    def test_the_success_appendage_strikes_twice_on_red(self) -> None:
        engine = self.scene(FIVE)
        engine.set_flag("P1", "ganen_sha", True)
        put_top(engine, find(engine, "tao", "diamonds"))
        mark = len(self.texts(engine))
        blow(engine, "diamonds", kind="tao")
        self.assertEqual((self.hp(engine, "AI1"), engine.times_used("P1", "huiguang:damage", "game")), (2, 2))
        self.told(engine, mark, "雪米进行辉光判定，翻开【桃】（diamonds:Q）。",
                  "雪米发动辉光，辉光：视为对关羽使用2张【杀】。",
                  "关羽受到雪米造成的1点杀伤害，体力降至3。",
                  "关羽受到雪米造成的1点杀伤害，体力降至2。")


class GanenTests(SkillCase):
    def test_two_points_of_blow_damage_settle_the_mission_as_a_success(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI2")
        blow(engine, "spades")
        self.assertEqual(engine.times_used("P1", "huiguang:damage", "game"), 1)
        self.finish_turn(engine, Router())
        blow(engine, "clubs", target="AI2")
        self.assertEqual((engine.times_used("P1", "huiguang:damage", "game"), self.hp(engine, "AI2")), (2, 3))
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router())
        self.assertEqual((engine.max_hp_of("P1"), "tianen" in engine.skills_of("P1"),
                          engine.flag("P1", "ganen_sha"), engine.flag("P1", "ganen_heal"),
                          engine.spent("P1", "ganen")), (3, True, True, None, True))
        self.told(engine, mark, "雪米发动感恩，感恩：使命成功，减1点体力上限，获得【天恩】。",
                  "雪米减1点体力上限（当前3/3）。", "雪米获得【天恩】。")

    def test_five_cards_gained_settle_it_as_a_failure(self) -> None:
        engine = self.scene(FIVE)
        for _ in range(5):
            engine.count_use("P1", "huiguang:cards", "game")
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router())
        self.assertEqual((engine.max_hp_of("P1"), "tianen" in engine.skills_of("P1"),
                          engine.flag("P1", "ganen_sha"), engine.flag("P1", "ganen_heal"),
                          engine.spent("P1", "ganen")), (4, False, None, True, True))
        self.told(engine, mark, "雪米发动感恩，感恩：使命失败，为滋养追加：若为红桃，其回复1点体力。")

    def test_where_both_hold_the_success_is_taken(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI2")
        blow(engine, "spades")
        self.finish_turn(engine, Router())
        blow(engine, "clubs", target="AI2")
        for _ in range(5):
            engine.count_use("P1", "huiguang:cards", "game")
        self.finish_turn(engine, Router())
        self.assertEqual((engine.max_hp_of("P1"), "tianen" in engine.skills_of("P1"),
                          engine.flag("P1", "ganen_sha"), engine.flag("P1", "ganen_heal"),
                          engine.spent("P1", "ganen")), (3, True, True, None, True))

    def test_the_mission_is_checked_once_and_not_before_it_holds(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "AI1")
        blow(engine, "spades")                      # one point of damage: nothing settles
        self.finish_turn(engine, Router())          # the preparation of the next turn passes unheeded
        self.assertEqual((engine.max_hp_of("P1"), engine.spent("P1", "ganen")), (4, False))
        engine.count_use("P1", "huiguang:damage", "game")
        self.fired(engine, "preparation", "P1", Router())
        self.assertEqual((engine.max_hp_of("P1"), "tianen" in engine.skills_of("P1"),
                          engine.spent("P1", "ganen")), (3, True, True))
