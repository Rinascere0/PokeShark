"""The skills of 索罗亚克 (zoroark): 幻影 and 大喊."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SEATS, SkillCase, option

HEROES = ("zoroark", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes of 大喊: 索罗亚克 with 曹操 next to it (the others ask nothing of their own)."""
SEED = 16548
"""The seed the scenes of 幻影 are laid out from (a duel): the match deals 巨钳螳螂 as the disguise with 艾路雷朵
opposite.  20261216 until 2026-12-24: the wild kingdom grew by the thirteen legends of the pack L00, and that
seed deals 凤王 with 雪妖女 opposite now -- a legend at a seat changes what the scenes hear.  No seed near the old
one deals the pair again; this one does."""
FIVE_SEED = 20261425
"""The seed of the game of five (the wrong accusation): the disguise 咚咚鼠, 猫头夜鹰 at AI2 to accuse, 比克提尼 at
AI4 to be accused (20261216 dealt 咚咚鼠, 巨钳螳螂 and 君主蛇 before the pool grew)."""
TABLE_SEED = 20261211
"""The seed of the table of 大喊 (``scene``, the helper's default): its ring puts 曹操 and 关羽 in the hero's reach.
The disguise it deals is 喵喵 (坚盾剑怪 until 2026-12-24, when the wild kingdom grew by the pack L00's thirteen)."""


class HuanyingTests(SkillCase):
    """幻影: the hero hides behind a second hero the match deals it, shown under its name, nothing said of it.
    At its first preparation it copies one of the disguise's copyable, unlocked skills.  After its first damage
    the table is told there is a zoroark among them; every other seat may accuse once at the start of its next
    turn -- a right accusation ends the disguise and draws the accuser one, a wrong one costs it a hand card."""

    def test_the_hero_hides_behind_the_disguise_and_takes_nothing_until_its_first_preparation(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=SEED)
        self.assertEqual((engine.flag("P1", "disguise"), engine._player("AI1").hero_id), ("scizor", "gallade"))
        self.assertEqual(engine.skills_of("P1"), ("huanying", "dahan"))           # nothing copied yet
        self.assertEqual((engine.name("P1"), engine._player("P1").hero_id), ("巨钳螳螂", "zoroark"))
        self.assertEqual((self.texts(engine), engine.in_state("P1", "disguised")),
                         (["正式对局已建立，使用160张牌组。"], True))          # nothing said of it
        route = Router({"huanying:skill": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "huanying:skill")])
        offered = [request for request in route.asked if request.kind == "huanying:skill"][0]
        self.assertEqual([item.choice_id for item in offered.options], ["jishi", "pass"])  # the disguise's one copyable skill
        self.assertEqual(engine.skills_of("P1"), ("huanying", "dahan", "jishi"))   # taken quietly
        self.assertEqual([line for line in self.texts(engine) if "技师" in line and "发动" in line], [])
        self.fired(engine, "preparation", "P1", Router({"huanying:skill": FIRST}))          # once: not offered again
        self.assertEqual(self.asked(route), [("P1", "huanying:skill")])

    def test_saying_no_copies_nothing_and_a_disguise_without_a_copyable_skill_is_not_asked_of(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=SEED)
        route = Router({"huanying:skill": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "huanying:skill")])
        self.assertEqual(engine.skills_of("P1"), ("huanying", "dahan"))
        self.fired(engine, "preparation", "P1", Router({"huanying:skill": FIRST}))          # declined once: not offered again
        self.assertEqual(engine.skills_of("P1"), ("huanying", "dahan"))
        engine = self.laid("zoroark", mode="five_player_identity", hero_pool="wild", seed=FIVE_SEED)
        engine.set_flag("P1", "disguise", "donphan")               # 顿甲: two limited skills, none copyable
        route = Router({"huanying:skill": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([kind for seat, kind in self.asked(route) if seat == "P1"],
                         [])                                       # nothing copyable: not even asked

    def test_after_its_first_damage_the_table_is_told_and_a_right_accusation_ends_the_disguise(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=SEED)
        self.clear_hand(engine)
        self.fired(engine, "preparation", "P1", Router({"huanying:skill": FIRST}))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.lines(engine, mark), ["巨钳螳螂受到艾路雷朵造成的1点技能伤害，体力降至3。",
                                                    "有人察觉：场上存在伪装的索罗亚克。"])
        self.assertEqual(engine.name("P1"), "巨钳螳螂")                    # still hidden: the others are told at their turns
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("AI1", "ask:huanying:question")])
        self.assertEqual(self.lines(engine, mark), [
            "艾路雷朵被告知：场上存在伪装的索罗亚克。",
            "艾路雷朵质疑巨钳螳螂：其伪装被识破，是索罗亚克。",
            "索罗亚克失去【技师】。",
            "索罗亚克解除伪装，露出索罗亚克的真身。",
            "艾路雷朵摸1张牌。",
        ])
        self.assertEqual((engine.name("P1"), engine.skills_of("P1")), ("索罗亚克", ("huanying", "dahan")))
        self.assertTrue(engine.flag("P1", "disguise_over"))

    def test_a_wrong_accusation_costs_a_hand_card_and_the_disguise_stands(self) -> None:
        engine = self.laid("zoroark", mode="five_player_identity", hero_pool="wild", seed=FIVE_SEED)
        self.clear_hand(engine)
        self.give(engine, "AI2", "tao", "tao")
        self.harm(engine, "AI1", "P1", 1, Router())
        self.it_is_the_turn_of(engine, "AI2")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="AI4"),
                        "ask:huanying:penalty": FIRST})
        self.fired(engine, "turn_started", "AI2", route)
        self.assertEqual(self.asked(route), [("AI2", "ask:huanying:question"), ("AI2", "ask:huanying:penalty")])
        self.assertEqual(self.lines(engine, mark), [
            "猫头夜鹰被告知：场上存在伪装的索罗亚克。",
            "猫头夜鹰质疑比克提尼：并非伪装，质疑者弃置一张手牌。",
            "猫头夜鹰弃置：【桃】。",
        ])
        self.assertEqual(self.hand_count(engine, "AI2"), 1)                # the wrong accusation's cost
        self.assertEqual(engine.name("P1"), "咚咚鼠")                    # the disguise stands: others may still ask
        route = Router()
        self.fired(engine, "turn_started", "AI2", route)
        self.assertEqual(self.asked(route), [])                            # its window is used up

    def test_nothing_is_asked_before_the_first_damage_or_at_the_heros_own_turn_start(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=SEED)
        self.clear_hand(engine)
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([], []))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.it_is_the_turn_of(engine, "P1")
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "P1", route)
        self.assertEqual((self.asked(route), engine.name("P1")), ([], "巨钳螳螂"))

    def test_the_hero_may_unmask_of_itself_in_its_play_phase(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=SEED)
        self.clear_hand(engine)
        self.assertIn("skill:huanying", self.action_ids(engine))
        mark = len(self.texts(engine))
        self.acted(engine, "skill:huanying", Router())
        self.assertEqual(self.lines(engine, mark), ["巨钳螳螂发动幻影，主动解除伪装。",
                                                    "索罗亚克解除伪装，露出索罗亚克的真身。"])
        self.assertEqual((engine.name("P1"), engine.in_state("P1", "disguised")), ("索罗亚克", False))
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:huanying")], [])


class DahanTests(SkillCase):
    """大喊: once a game, in its play phase the hero unmasks first, deals one damage to every other seat in its
    attack range; then each of them with less vigour than the hero may use a 杀 without distance limit at it."""

    def test_it_unmasks_first_hurts_every_seat_in_the_attack_range_by_one_and_a_weaker_one_may_answer(self) -> None:
        engine = self.scene(HEROES, seed=TABLE_SEED)                  # the match deals 索罗亚克 a disguise: here it is shown as 喵喵
        self.clear_hand(engine)
        self.give(engine, "P1", "shan")
        self.assertIn("skill:dahan", self.action_ids(engine))
        mark = len(self.texts(engine))
        route = Router({"AI1:ask:dahan": YES, "AI3:ask:dahan": PASS,
                        "flash": lambda request: option(request, category="flash")})
        self.acted(engine, "skill:dahan", route)
        self.assertEqual(self.asked(route), [("AI1", "ask:dahan"), ("P1", "flash"), ("AI3", "ask:dahan")])
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [4, 3, 3, 3, 4])   # the seats in reach only
        self.assertEqual(self.kinds(engine, "P1"), [])
        self.assertEqual(self.lines(engine, mark), [
            "喵喵发动大喊，先解除伪装。",
            "索罗亚克解除伪装，露出索罗亚克的真身。",
            "索罗亚克发动大喊，对攻击范围内的角色各造成1点伤害。",
            "曹操受到索罗亚克造成的1点技能伤害，体力降至3。",
            "关羽受到索罗亚克造成的1点技能伤害，体力降至3。",
            "曹操视为使用【杀】对索罗亚克。",
            "【杀】已锁定索罗亚克为实际目标。",
            "索罗亚克打出或视为打出【闪】。",
        ])
        self.assertTrue(engine.spent("P1", "dahan"))                       # once a game
        self.assertEqual((engine.name("P1"), engine.in_state("P1", "disguised")), ("索罗亚克", False))
        self.assertEqual(self.action_ids(engine), [])

    def test_the_weaker_seats_may_decline_and_one_that_dies_of_it_is_not_asked(self) -> None:
        engine = self.scene(HEROES, seed=TABLE_SEED)
        self.clear_hand(engine)
        engine._player("AI3").hp = 1
        mark = len(self.texts(engine))
        route = Router({"ask:dahan": PASS})
        self.acted(engine, "skill:dahan", route)
        self.assertEqual(self.asked(route), [("AI1", "ask:dahan")])        # 关羽 died of it: not asked
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 3))
        self.assertFalse(engine._player("AI3").alive)
        self.assertIn("关羽受到索罗亚克造成的1点技能伤害，体力降至0。", self.lines(engine, mark))
        self.assertIn("关羽阵亡，身份公开。", self.lines(engine, mark))
