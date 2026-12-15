"""The skills of 水晶灯火灵 (chandelure): 穿透 and 引火."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase

FIVE = ("chandelure", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes of five: the seats after the hero are 曹操, 司马懿, 关羽 and 吕布, seated clockwise
曹操 → 司马懿 → 吕布 → 关羽."""


class ChuantouTests(SkillCase):
    def test_a_kill_that_hurts_deems_one_at_a_neighbour_of_the_hurt(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        seen = {"n": 0}

        def rule(request) -> str:
            seen["n"] += 1
            return "target:AI2" if seen["n"] == 1 else PASS

        route = Router({"chuantou:seat": rule})
        self.acted(engine, "play:kill", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [3, 2, 4, 4])
        asks = [r for r in route.asked if r.kind == "chuantou:seat"]
        self.assertEqual([(r.player_id, [o.choice_id for o in r.options]) for r in asks],
                         [("P1", ["pass", "target:AI2"]), ("P1", ["pass", "target:AI4"])])
        self.told(engine, mark, "水晶灯火灵发动穿透，视为使用【杀】对司马懿。",
                  "司马懿受到水晶灯火灵造成的1点杀伤害，体力降至2。")

    def test_the_chain_goes_on_and_never_names_a_player_twice(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        seen = {"n": 0}

        def rule(request) -> str:
            seen["n"] += 1
            return ("target:AI2", "target:AI4", "target:AI3")[seen["n"] - 1]

        route = Router({"chuantou:seat": rule})
        self.acted(engine, "play:kill", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [3, 2, 3, 3])
        # the chain went 曹操 → 司马懿 → 吕布 → 关羽: each ask offers the neighbours not named yet, and after
        # 关羽 the chain has nobody left to offer, so it is not asked again
        asks = [r for r in route.asked if r.kind == "chuantou:seat"]
        self.assertEqual([(r.player_id, [o.choice_id for o in r.options]) for r in asks],
                         [("P1", ["pass", "target:AI2"]), ("P1", ["pass", "target:AI4"]),
                          ("P1", ["pass", "target:AI3"])])
        self.told(engine, mark, "关羽受到水晶灯火灵造成的1点杀伤害，体力降至3。")

    def test_saying_no_and_the_heros_own_seat_end_the_chain(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"chuantou:seat": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual([self.hp(engine, seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [3, 3, 4, 4])
        self.assertEqual(self.lines(engine, mark)[-1:], ["曹操受到水晶灯火灵造成的1点杀伤害，体力降至3。"])
        engine = self.scene(("chandelure", "caocao"))                  # a duel: the hurt's only neighbour is the hero
        self.clear_hand(engine)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        route = Router({"chuantou:seat": "target:AI1"})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 3)                    # no neighbour but the hero: nothing offered
        self.assertEqual([(r.player_id, r.kind) for r in route.asked if r.kind == "chuantou:seat"], [])

    def test_the_deemed_kill_does_not_count_and_keeps_the_nature(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "sha")
        seen = {"n": 0}

        def rule(request) -> str:
            seen["n"] += 1
            return "target:AI2" if seen["n"] == 1 else PASS

        mark = len(self.texts(engine))
        route = Router({"chuantou:seat": rule, "yinhuo": YES})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")        # arm 引火 and keep the vigour: the 杀 burns
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)                    # the 杀 itself: fire, two points
        self.assertEqual(self.hp(engine, "AI2"), 2)                    # the deemed kill: one point
        # the 杀 of the hand is the only use the phase counts: the deemed kill added nothing to it
        self.assertEqual(engine._kill_uses.get("P1", 0), 1)
        self.told(engine, mark, "司马懿受到水晶灯火灵造成的1点火属性杀伤害，体力降至2。")


class YinhuoTests(SkillCase):
    def test_a_fire_hit_may_be_kept_off_and_the_next_kill_burns(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "sha")
        self.harm(engine, "AI1", "P1", 1, Router(), nature="fire")     # not asked to stop this one: 3 → 2
        mark = len(self.texts(engine))
        route = Router({"yinhuo": YES})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")
        self.assertEqual(self.hp(engine, "P1"), 2)                     # prevented: the vigour stands as it was
        self.assertEqual(self.asked(route), [("P1", "yinhuo")])
        self.acted(engine, "play:kill", Router({"chuantou:seat": PASS}))
        self.assertEqual(self.hp(engine, "AI1"), 2)                    # the next 杀 burns and comes in two
        self.told(engine, mark, "水晶灯火灵发动引火，防止之，令下一张【杀】改为火【杀】且伤害+1。",
                  "曹操受到水晶灯火灵造成的2点火属性杀伤害，体力降至2。")

    def test_once_a_turn_and_not_for_other_fire(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router({"yinhuo": YES})
        self.harm(engine, "AI1", "P1", 1, route)                       # not fire: not asked
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")
        self.assertEqual(self.asked(route), [("P1", "yinhuo")])
        self.assertEqual(self.hp(engine, "P1"), 2)                     # prevented
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")        # once a turn: not asked again
        self.assertEqual(self.asked(route), [("P1", "yinhuo")])
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_a_dodged_kill_has_said_the_fire_on_itself(self) -> None:
        engine = self.scene(FIVE)
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        self.give(engine, "P1", "crossbow")                            # two 杀 of the phase
        self.acted(engine, "equip:crossbow", Router({}))
        self.give(engine, "P1", "sha")
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "shan")
        route = Router({"yinhuo": YES})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")        # arm 引火
        dodging = Router({"flash": lambda r: next(o.choice_id for o in r.options if o.choice_id.startswith("flash:"))})
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", dodging)
        self.assertEqual(self.hp(engine, "AI1"), 4)                    # dodged: the fire was said on this 杀 all the same
        self.acted(engine, "play:kill", Router({}))
        self.assertEqual(self.hp(engine, "AI1"), 3)                    # the next 杀 is an ordinary one
        self.told(engine, mark, "曹操受到水晶灯火灵造成的1点杀伤害，体力降至3。")

    def test_saying_no_keeps_the_damage_whole(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        route = Router({"yinhuo": PASS})
        self.harm(engine, "AI1", "P1", 1, route, nature="fire")
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.said(engine, "引火"), 0)
