"""The skills of 巨金怪 (metagross): 净体 and 硬爪."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, option

FIVE = ("metagross", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""


class JingtiTests(SkillCase):
    def test_what_the_hero_deals_is_not_lowered_by_a_skill_that_makes_damage_less(self) -> None:
        engine = self.scene(("metagross", "latias"))                         # the hero holds three 雾 of the 拉帝亚斯
        self.clear_hand(engine)
        sha = self.give(engine, "P1", "sha")[0]
        self.drive(engine, engine.to_pile("P1", "fog", self.give(engine, "AI1", "sha", "sha", "sha")), Router())
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router(), kind=DamageKind.KILL, card_id=sha)
        self.assertEqual(self.hp(engine, "AI1"), 3)                          # three 雾: the first damage of a turn less by one
        self.assertEqual(self.lines(engine, mark), ["拉帝亚斯受到巨金怪造成的1点杀伤害，体力降至3。"])
        plain = self.scene(("guanyu", "latias"))                             # the same 杀 of a hero without 净体
        self.clear_hand(plain)
        sha = self.give(plain, "P1", "sha")[0]
        self.drive(plain, plain.to_pile("P1", "fog", self.give(plain, "AI1", "sha", "sha", "sha")), Router())
        self.harm(plain, "P1", "AI1", 1, Router(), kind=DamageKind.KILL, card_id=sha)
        self.assertEqual(self.hp(plain, "AI1"), 4)
        self.assertEqual(self.lines(plain, 1),
                         ["拉帝亚斯发动迷雾，本次伤害-1。", "对拉帝亚斯的伤害被防止。"])                # the gate names the skill that brought it to nothing (PENDING 142)

    def test_what_the_hero_deals_is_not_lowered_by_dunzi(self) -> None:
        engine = self.scene(("metagross", "aegislash"))
        self.clear_hand(engine)
        sha = self.give(engine, "P1", "sha")[0]
        mark = len(self.texts(engine))
        route = Router({"dunzi:pay": PASS})
        self.harm(engine, "P1", "AI1", 2, route, kind=DamageKind.KILL, card_id=sha)
        self.assertEqual(self.hp(engine, "AI1"), 1)                 # 3 - 2: the floor holds what it was before any skill spoke
        self.assertEqual(self.hand_count(engine, "P1"), 1)          # the pay was declined, the 杀 stays
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到巨金怪造成的2点杀伤害，体力降至1。"])

    def test_what_the_hero_takes_is_ordinary_damage(self) -> None:
        engine = self.scene(("metagross", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router(), nature="fire")
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.lines(engine, mark), ["巨金怪受到关羽造成的2点技能伤害，体力降至2。"])

    def test_a_damage_lowered_by_a_trigger_after_the_gate_is_not_lowered_either(self) -> None:
        engine = self.scene(("metagross", "aegislash"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", Router({"ask:dunzi:pay": PASS}))
        self.assertEqual(self.hp(engine, "AI1"), 2)


class YingzhaoTests(SkillCase):
    def test_a_kill_that_hits_at_distance_one_is_made_two_for_a_basic_card_and_saying_no_leaves_it_at_one(self) -> None:
        engine = self.scene(("metagross", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"yingzhao:cost": lambda request: option(request, words="桃")})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.kinds(engine, "P1"), ["shan"])
        self.assertEqual(self.asked(route), [("P1", "yingzhao:cost")])
        self.told(engine, mark, "【杀】已锁定关羽为实际目标。", "巨金怪发动硬爪，弃置【桃】。", "关羽受到巨金怪造成的2点杀伤害，体力降至2。")
        engine = self.scene(("metagross", "guanyu"))                          # saying no: the 杀 stays at one
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        route = Router({"yingzhao:cost": PASS})
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, ["tao"]))
        self.assertEqual(self.asked(route), [("P1", "yingzhao:cost")])

    def test_not_asked_at_distance_two(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.equip(engine, "P1", "qinggang_sword")                           # a reach of two
        sha = self.give(engine, "P1", "sha", "tao")[0]
        self.give(engine, "AI2", "shan")
        mark = len(self.texts(engine))
        route = Router({"AI2:flash": PASS})
        self.play(engine, f"play:kill:{sha}:AI2", route)                     # the 杀 at the seat across
        self.assertEqual(self.hp(engine, "AI2"), 3)
        self.assertEqual(self.asked(route), [("AI2", "flash")])
        self.assertEqual(self.lines(engine, mark)[-1], "张飞受到巨金怪造成的1点杀伤害，体力降至3。")

    def test_not_asked_without_a_basic_card_to_pay_or_when_the_kill_is_dodged(self) -> None:
        engine = self.scene(("metagross", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "crossbow")
        route = Router()
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "AI1"), self.asked(route)), (3, []))
        engine = self.scene(("metagross", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "shan")
        route = Router({"flash": lambda request: option(request, words="闪")})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash")])
        self.assertEqual(self.said(engine, "硬爪"), 0)
