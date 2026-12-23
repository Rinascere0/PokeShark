"""The skills of 拉帝亚斯 (latias): 迷雾 and 净化."""

from __future__ import annotations

from pokeshark.engine.gameplay import GameEngine

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

TABLE = ("latias", "guanyu", "lvbu", "machao", "zhaoyun")
"""The table of the scenes: 拉帝亚斯 with 关羽 next to it and 吕布 across."""


class MiwuTests(SkillCase):
    def test_the_damage_lets_the_hero_draw_one_and_lay_a_fog_and_saying_no_lays_none(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        first, _, _ = self.give(engine, "P1", "tao", "tao", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.top(engine, "draw_two")                              # the card the skill draws is pinned
        route = Router({"miwu": YES, "miwu:put": lambda request: option(request, value=first)})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "miwu"), ("P1", "miwu:put")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "tao", "draw_two"])  # one drawn, one laid
        self.assertEqual(self.pile_kinds(engine, "AI1", "fog"), ["tao"])
        self.assertEqual(engine.distance("AI1", "P1"), 2)                            # one fog already makes it further
        self.assertEqual(engine.distance("P1", "AI1"), 1)                            # the hero's own reach unchanged
        self.told(engine, mark, "关羽受到拉帝亚斯造成的1点技能伤害，体力降至3。", "拉帝亚斯摸1张牌。",
                  "拉帝亚斯发动迷雾，将【桃】（hearts:3）置于关羽的武将牌上方，称为【雾】。",
                  "拉帝亚斯发动迷雾，关羽持有1张【雾】：与你的距离+1。")
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao", "tao")
        self.clear_hand(engine, "AI1")
        route = Router({"miwu": PASS})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "miwu")])
        self.assertEqual(engine.piles_of("AI1"), ())
        self.assertEqual(self.hand_count(engine, "P1"), 3)

    def test_it_is_laid_from_the_hand_and_twice_a_turn_at_most(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        first, second, third = self.give(engine, "P1", "tao", "tao", "tao")
        self.clear_hand(engine, "AI1")
        self.top(engine, "draw_two", "indulgence")                # the cards the skill draws are pinned
        route = Router({"miwu": YES, "miwu:put": lambda request: option(request, value=first)})
        self.harm(engine, "P1", "AI1", 1, route)
        mark = len(self.texts(engine))
        route = Router({"miwu": YES, "miwu:put": lambda request: option(request, value=second)})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "miwu"), ("P1", "miwu:put")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "draw_two", "indulgence"])  # one drawn each time, none thrown away
        self.assertEqual(len(self.pile(engine, "AI1", "fog")), 2)
        self.assertEqual(engine.distance("AI1", "P1"), 2)                    # further, however many the holder has ...
        self.assertEqual(engine.distance("P1", "AI1"), 1)                            # ... never further than by one
        self.told(engine, mark, "拉帝亚斯发动迷雾，关羽持有2张【雾】：与你的距离+1。")
        route = Router()
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [])                                # twice a turn, and it was twice
        self.assertEqual(len(self.pile(engine, "AI1", "fog")), 2)

    def test_three_fogs_are_all_a_holder_takes_and_three_still_first_damage_less_by_one(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        fogs = self.give(engine, "AI1", "tao", "tao", "tao", "tao")         # what three uses of 迷雾 leave, and one spare
        self.clear_hand(engine, "P1")
        self.drive(engine, engine.to_pile("AI1", "fog", fogs[:3]), Router())
        self.assertEqual(engine.distance("AI1", "P1"), 2)
        route = Router({"miwu": YES, "miwu:put": FIRST})
        self.give(engine, "P1", "tao")
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.asked(route), [])                              # at three the hero is not asked again
        self.assertEqual(len(self.pile(engine, "AI1", "fog")), 3)
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.hp(engine, "P1"), 4)                                   # less by one: nothing
        self.assertEqual(engine.flag("AI1", "miwu_first"), 3)                       # this turn's first, counted
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.hp(engine, "P1"), 3)                                   # the second is as it was
        self.assertEqual(self.asked(route), [])
        self.told(engine, mark, "对拉帝亚斯的伤害被防止。", "拉帝亚斯受到关羽造成的1点技能伤害，体力降至3。")


class JinghuaTests(SkillCase):
    def fogs(self, *counts: tuple[str, int]) -> GameEngine:
        """A scene where each seat named holds as many 雾 (laid by hand: what 迷雾 leaves)."""
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        for seat, count in counts:
            self.drive(engine, engine.to_pile(seat, "fog", self.give(engine, seat, *(["tao"] * count))), Router())
        return engine

    def test_clearing_three_fogs_turns_the_holder_over_and_spends_the_skill(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.assertEqual(self.action_ids(engine), [])                                # no fog anywhere: no button
        engine = self.fogs(("AI1", 3))
        mark = len(self.texts(engine))
        route = Router({"jinghua:who": lambda request: "AI1" if any(item.choice_id == "AI1" for item in request.options) else "stop",
                        "jinghua:what": "clear"})
        self.acted(engine, "skill:jinghua", route)
        self.assertEqual(self.asked(route), [("P1", "jinghua:who"), ("P1", "jinghua:what")])
        self.assertEqual(self.pile(engine, "AI1", "fog"), ())
        self.assertTrue(engine.is_turned_over("AI1"))
        self.assertTrue(engine.spent("P1", "jinghua"))
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        self.told(engine, mark, "拉帝亚斯发动净化，弃置关羽的3张【雾】。", "关羽的武将牌翻面。")

    def test_clearing_fewer_than_three_makes_the_holder_throw_away_as_many_cards(self) -> None:
        engine = self.fogs(("AI1", 1))
        self.give(engine, "AI1", "tao", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"jinghua:who": lambda request: "AI1" if any(item.choice_id == "AI1" for item in request.options) else "stop",
                        "jinghua:what": "clear", "ask:jinghua:discard": FIRST})
        self.acted(engine, "skill:jinghua", route)
        self.assertEqual(self.asked(route), [("P1", "jinghua:who"), ("P1", "jinghua:what"),
                                             ("AI1", "ask:jinghua:discard")])
        self.assertEqual(self.hand_count(engine, "AI1"), 2)
        self.assertEqual(self.pile(engine, "AI1", "fog"), ())
        self.assertFalse(engine.is_turned_over("AI1"))
        self.told(engine, mark, "拉帝亚斯发动净化，弃置关羽的1张【雾】。")

    def test_taking_gives_the_holder_its_own_fog_in_its_hand(self) -> None:
        engine = self.fogs(("AI1", 1), ("AI2", 1))
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        # the second who names 吕布 alone; the rule answers 关羽 where offered and 不再选择 otherwise
        route = Router({"jinghua:who": lambda request: "AI1" if any(item.choice_id == "AI1" for item in request.options) else "stop",
                        "jinghua:what": "take"})
        self.acted(engine, "skill:jinghua", route)
        self.assertEqual(self.asked(route), [("P1", "jinghua:who"), ("P1", "jinghua:what"), ("P1", "jinghua:who")])
        self.assertEqual(self.hand_count(engine, "AI1"), 1)                  # its own fog, in the hand
        self.assertEqual(len(self.pile(engine, "AI1", "fog")), 0)
        self.assertEqual(len(self.pile(engine, "AI2", "fog")), 1)            # another's fog is another's
        self.assertTrue(engine.spent("P1", "jinghua"))
        self.told(engine, mark, "拉帝亚斯发动净化，令关羽获得其1张【雾】。")
