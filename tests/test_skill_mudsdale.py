"""The skills of 重泥挽马 (mudsdale): 耐力, 马力 and 坚岩."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

FIVE = ("mudsdale", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of the scenes of five: 关羽 and 赵云 next to the hero, 张飞 and 吕布 across."""


class NailiTests(SkillCase):
    def test_damage_lets_the_hero_draw_and_lay_a_mud_and_gains_jianyan(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"naili": YES, "naili:put": FIRST})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.hand_count(engine, "P1"), 1)                  # drew one, laid one
        self.assertEqual(self.pile_kinds(engine, "P1", "mud"), ["tao"])
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali", "jianyan"))
        self.assertEqual(self.asked(route), [("P1", "naili"), ("P1", "naili:put")])
        self.told(engine, mark, "重泥挽马受到关羽造成的1点技能伤害，体力降至3。", "重泥挽马发动耐力，摸一张牌。", "重泥挽马摸1张牌。",
                   "重泥挽马发动耐力，将【桃】", "称为【泥】", "重泥挽马获得【坚岩】。")
        engine = self.scene(("mudsdale", "guanyu"))                          # a card of the equipment area may be the mud
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        route = Router({"naili": YES, "naili:put": lambda request: option(request, words="诸葛连弩")})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.pile_kinds(engine, "P1", "mud"), ["crossbow"])
        self.assertEqual(len(self.cards(engine, "P1", equipment=True)), 1)    # the card drawn, and no equipment left
        self.assertIn("jianyan", engine.skills_of("P1"))

    def test_saying_no_lays_nothing(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        route = Router({"naili": PASS})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (3, 1))
        self.assertEqual(self.pile(engine, "P1", "mud"), ())
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali"))
        self.assertEqual(self.asked(route), [("P1", "naili")])
        self.assertEqual(self.said(engine, "发动耐力"), 0)

    def test_at_the_preparation_the_mud_is_discarded_or_handed_over_and_jianyan_goes_with_it(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"naili:give": "discard"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "mali"), ("P1", "naili:give")])
        self.assertEqual(self.pile(engine, "P1", "mud"), ())
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali"))
        self.told(engine, mark, "重泥挽马发动耐力，弃置1张【泥】。", "重泥挽马失去【坚岩】。")
        engine = self.scene(("mudsdale", "guanyu"))                          # or it is handed to another player
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"naili:give": "target:AI1"}))
        self.assertEqual((self.pile_kinds(engine, "AI1", "mud"), self.pile(engine, "P1", "mud")), (["tao"], ()))
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali"))
        self.assertNotIn("jianyan", engine.skills_of("AI1"))                  # the mud is not the skill
        self.told(engine, mark, "重泥挽马发动耐力，将1张【泥】交给关羽。", "重泥挽马失去【坚岩】。")


class JianyanTests(SkillCase):
    def test_damage_not_more_than_the_mud_is_prevented(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.asked(route), [])                             # no damage: 耐力 is not asked either
        self.told(engine, mark, "重泥挽马的【坚岩】防止了这次伤害。")

    def test_damage_over_the_mud_goes_through(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())                          # kept off by the one mud
        self.harm(engine, "AI1", "P1", 2, Router({"naili": PASS}))
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(len(self.pile(engine, "P1", "mud")), 1)
        self.told(engine, mark, "重泥挽马的【坚岩】防止了这次伤害。", "重泥挽马受到关羽造成的2点技能伤害，体力降至1。")

    def test_two_mud_keep_off_two(self) -> None:
        engine = self.scene(("mudsdale", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        self.harm(engine, "AI1", "P1", 2, Router({"naili": YES, "naili:put": FIRST}))
        self.assertEqual(len(self.pile(engine, "P1", "mud")), 2)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router())
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.lines(engine, mark), ["重泥挽马的【坚岩】防止了这次伤害。"])


class MaliTests(SkillCase):
    def test_at_the_preparation_the_mud_is_discarded_and_as_many_players_take_one_damage(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        self.harm(engine, "AI1", "P1", 2, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"mali": YES, "mali:targets": ("target:AI1", "target:AI2")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("P1", "AI1", "AI2", "AI3", "AI4")], [1, 3, 3, 4, 4])
        self.assertEqual(self.pile(engine, "P1", "mud"), ())
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali"))
        self.assertEqual(self.asked(route), [("P1", "mali"), ("P1", "mali:targets")])
        self.assertTrue(engine.spent("P1", "mali"))
        self.told(engine, mark, "重泥挽马发动马力，弃置2张【泥】。", "关羽受到重泥挽马造成的1点技能伤害，体力降至3。",
                   "张飞受到重泥挽马造成的1点技能伤害，体力降至3。", "重泥挽马失去【坚岩】。")
        engine._player("P1").hp = 4                                           # used once a game: a new mud is only handed over
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        route = Router({"naili:give": "discard"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "naili:give")])

    def test_saying_no_keeps_the_mud_for_naili_to_hand_over(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"mali": PASS, "naili:give": "discard"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [4, 4, 4, 4])
        self.assertFalse(engine.spent("P1", "mali"))
        self.assertEqual(self.asked(route), [("P1", "mali"), ("P1", "naili:give")])
        self.told(engine, mark, "重泥挽马发动耐力，弃置1张【泥】。")

    def test_fewer_targets_than_mud_may_be_chosen(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao", "tao")
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        self.harm(engine, "AI1", "P1", 2, Router({"naili": YES, "naili:put": FIRST}))
        mark = len(self.texts(engine))
        route = Router({"mali": YES, "mali:targets": "target:AI4"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [4, 4, 4, 3])
        self.assertEqual(self.pile(engine, "P1", "mud"), ())
        self.assertEqual(engine.skills_of("P1"), ("naili", "mali"))
        self.told(engine, mark, "重泥挽马发动马力，弃置2张【泥】。", "吕布受到重泥挽马造成的1点技能伤害，体力降至3。")
