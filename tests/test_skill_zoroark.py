"""The skills of 索罗亚克 (zoroark): 幻影 and 大喊."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SEATS, SkillCase, option

HEROES = ("zoroark", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes of 大喊: 索罗亚克 with 曹操 next to it (the others ask nothing of their own)."""


class HuanyingTests(SkillCase):
    """幻影: the hero hides behind a second hero the match deals it, shown under its name, with its skills that are
    not locked and nothing said of it.  After its first damage every other seat is told at the start of its next
    turn and may accuse; a right accusation ends the disguise, and after a wrong one or when all gave up it can never
    be questioned again."""

    def test_the_hero_hides_behind_the_disguise_and_takes_its_unlocked_skills_unsaid(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=20261211)
        self.assertEqual((engine.flag("P1", "disguise"), engine._player("AI1").hero_id), ("flygon", "kangaskhan"))
        self.assertEqual(engine.skills_of("P1"), ("huanying", "dahan", "liusha", "shayu"))     # not its locked 浮游
        self.assertEqual((engine.name("P1"), engine._player("P1").hero_id), ("沙漠蜻蜓", "zoroark"))
        self.assertEqual(self.texts(engine), ["正式对局已建立，使用108张标准牌组。"])          # nothing said of it
        engine = self.laid("zoroark", mode="five_player_identity", hero_pool="wild", seed=20261211)
        self.assertEqual((engine.flag("P1", "disguise"), engine.skills_of("P1")),
                         ("clefable", ("huanying", "dahan", "zhangsheng", "yueguang")))

    def test_after_its_first_damage_a_right_accusation_at_a_seats_turn_start_ends_the_disguise(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=20261211)
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.lines(engine, mark), ["沙漠蜻蜓受到袋龙造成的1点技能伤害，体力降至3。"])
        self.assertEqual(engine.name("P1"), "沙漠蜻蜓")                    # still hidden: the others are told later
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("AI1", "ask:huanying:question")])
        self.assertEqual(self.lines(engine, mark), [
            "袋龙被告知：场上存在伪装的索罗亚克。",
            "袋龙质疑沙漠蜻蜓：其伪装被识破，是索罗亚克。",
            "索罗亚克失去【流沙】。",
            "索罗亚克失去【沙狱】。",
        ])
        self.assertEqual((engine.name("P1"), engine.skills_of("P1")), ("索罗亚克", ("huanying", "dahan")))
        self.assertTrue(engine.flag("P1", "disguise_over"))

    def test_when_all_give_up_or_the_accusation_is_wrong_the_disguise_is_safe_for_good(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=20261211)
        self.clear_hand(engine)
        self.harm(engine, "AI1", "P1", 1, Router())
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": PASS})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)),
                         ([("AI1", "ask:huanying:question")], ["袋龙被告知：场上存在伪装的索罗亚克。"]))
        self.assertTrue(engine.flag("P1", "huanying_safe"))                # the only other seat gave up
        self.assertEqual((engine.name("P1"), engine.skills_of("P1")),
                         ("沙漠蜻蜓", ("huanying", "dahan", "liusha", "shayu")))
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([], []))   # never asked again
        engine = self.laid("zoroark", mode="five_player_identity", hero_pool="wild", seed=20261212)
        self.clear_hand(engine)
        self.harm(engine, "AI1", "P1", 1, Router())
        self.it_is_the_turn_of(engine, "AI2")
        mark = len(self.texts(engine))
        route = Router({"ask:huanying:question": lambda request: option(request, value="AI4")})
        self.fired(engine, "turn_started", "AI2", route)
        self.assertEqual(self.asked(route), [("AI2", "ask:huanying:question")])
        self.assertEqual(self.lines(engine, mark), [
            "猫头夜鹰被告知：场上存在伪装的索罗亚克。",
            "猫头夜鹰质疑巨金怪：并非伪装。索罗亚克的伪装无法再次被质疑。",
        ])
        self.assertTrue(engine.flag("P1", "huanying_safe"))
        self.assertEqual(engine.name("P1"), "贪心栗鼠")
        self.it_is_the_turn_of(engine, "AI4")
        route = Router({"ask:huanying:question": lambda request: option(request, value="P1")})
        self.fired(engine, "turn_started", "AI4", route)
        self.assertEqual(self.asked(route), [])                            # never questioned again

    def test_nothing_is_asked_before_the_first_damage_or_at_the_heros_own_turn_start(self) -> None:
        engine = self.laid("zoroark", hero_pool="wild", seed=20261211)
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
        self.assertEqual((self.asked(route), engine.name("P1")), ([], "沙漠蜻蜓"))


class DahanTests(SkillCase):
    """大喊: once a game, in its play phase the hero deals one damage to every other seat in its attack range; then
    each of them with less vigour than the hero may use a 杀 at it."""

    def test_it_hurts_every_seat_in_the_attack_range_by_one_and_a_weaker_one_may_answer_with_a_kill(self) -> None:
        engine = self.scene(HEROES)                  # the match deals 索罗亚克 a disguise: here it is shown as 许褚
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
            "许褚发动大喊，对攻击范围内的角色各造成1点伤害。",
            "曹操受到许褚造成的1点技能伤害，体力降至3。",
            "关羽受到许褚造成的1点技能伤害，体力降至3。",
            "曹操视为使用【杀】对许褚。",
            "【杀】已锁定许褚为实际目标。",
            "许褚打出或视为打出【闪】。",
        ])
        self.assertTrue(engine.spent("P1", "dahan"))                       # once a game
        self.assertEqual(self.action_ids(engine), [])

    def test_the_weaker_seats_may_decline_and_one_that_dies_of_it_is_not_asked(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        engine._player("AI3").hp = 1
        mark = len(self.texts(engine))
        route = Router({"ask:dahan": PASS})
        self.acted(engine, "skill:dahan", route)
        self.assertEqual(self.asked(route), [("AI1", "ask:dahan")])        # 关羽 died of it: not asked
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 3))
        self.assertFalse(engine._player("AI3").alive)
        self.assertEqual(self.lines(engine, mark), [
            "许褚发动大喊，对攻击范围内的角色各造成1点伤害。",
            "曹操受到许褚造成的1点技能伤害，体力降至3。",
            "关羽受到许褚造成的1点技能伤害，体力降至0。",
            "关羽阵亡，身份公开。",
        ])
