"""The skills of 路卡利欧 (lucario): 波动 and 波导."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("lucario", "caocao")
RING = ("lucario", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the ring scenes: 关羽 at distance 1 across the ring, 司马懿 and 吕布 at 2."""


class BodongTests(SkillCase):
    def test_a_committed_kill_gains_one_more_target_at_distance_one(self) -> None:
        engine = self.scene(RING)
        self.assertEqual([engine.distance("P1", seat) for seat in ("AI1", "AI2", "AI3", "AI4")], [1, 2, 1, 2])
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI3")
        mark = len(self.texts(engine))
        route = Router({"bodong:add": lambda request: option(request, value="AI3")})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "bodong:add"), ("AI1", "flash"), ("P1", "bodao"), ("AI1", "jianxiong"),
                                             ("P1", "bodao")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI3")), (3, 3))
        self.told(engine, mark, "路卡利欧发动波动，增加关羽为目标。", "【杀】已锁定曹操为实际目标。",
                  "曹操受到路卡利欧造成的1点杀伤害，体力降至3。", "【杀】已锁定关羽为实际目标。",
                  "关羽受到路卡利欧造成的1点杀伤害，体力降至3。")

    def test_only_the_others_at_distance_one_are_offered_and_saying_no_adds_none(self) -> None:
        engine = self.scene(RING)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"bodong:add": PASS})
        self.acted(engine, "play:kill", route)
        offered = [request for request in route.asked if request.kind == "bodong:add"][0]
        self.assertEqual(sorted(item.choice_id for item in offered.options),
                         ["pass", "target:AI3"])                       # 曹操 aimed at, 司马懿 and 吕布 beyond 1
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "bodong:add"], ["bodong:add"])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI3")), (3, 4))
        self.assertEqual(self.said(engine, "发动波动"), 0)

    def test_the_seat_aimed_at_is_not_offered_and_saying_no_leaves_one_target(self) -> None:
        engine = self.scene(RING)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"bodong:add": PASS, "bodao": PASS})
        self.acted(engine, "play:kill", route)
        offered = [request for request in route.asked if request.kind == "bodong:add"][0]
        self.assertEqual(sorted(item.choice_id for item in offered.options), ["pass", "target:AI3"])
        self.assertEqual(self.hp(engine, "AI1"), 3)                    # the one target, as ever
        self.assertEqual(len([kind for _, kind in self.asked(route) if kind == "bodao"]), 1)


class BodaoTests(SkillCase):
    def test_it_may_prevent_the_damage_it_is_about_to_deal_and_draw_the_amount(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"bodao": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "bodao")])
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.assertEqual(self.hand_count(engine, "P1"), 2)             # the 杀 was used, one card drawn for it
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("play:kill")])
        self.told(engine, mark, "路卡利欧使用【杀】", "路卡利欧发动波导，防止了对曹操的伤害", "路卡利欧摸1张牌")

    def test_it_is_once_a_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"bodao": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 4)
        self.equip(engine, "P1", "crossbow")
        route = Router({"bodao": YES})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "bodao"], [])
        self.assertEqual(self.hp(engine, "AI1"), 3)                    # dealt in full

    def test_the_source_of_a_damage_may_prevent_it_draws_the_amount_and_the_hero_draws_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"ask:bodao": YES})
        self.harm(engine, "AI1", "P1", 2, route)
        self.assertEqual(self.asked(route), [("AI1", "ask:bodao")])    # the source is asked, not the hero
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual((self.hand_count(engine, "AI1"), self.hand_count(engine, "P1")), (2, 2))
        self.assertEqual(self.lines(engine, mark), ["路卡利欧发动波导，曹操防止了这次伤害。", "曹操摸2张牌。", "路卡利欧摸1张牌。"])
        self.harm(engine, "AI1", "P1", 2, Router({"ask:bodao": PASS}))
        self.assertEqual(self.hp(engine, "P1"), 1)                     # refused: dealt in full

    def test_a_sourceless_damage_is_asked_of_nobody_and_a_refused_one_is_dealt(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"ask:bodao": YES, "bodao": YES})
        self.harm(engine, None, "P1", 2, route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual((self.hp(engine, "P1"), len(self.lines(engine, mark))), (1, 1))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        route = Router({"bodao": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "bodao"], ["bodao"])
        self.assertEqual(self.hp(engine, "AI1"), 3)
