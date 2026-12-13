"""The skills of 沙漠蜻蜓 (flygon): 浮游, 流沙 and 沙狱."""

from __future__ import annotations

from pokeshark.engine.actions import DecisionRequest
from pokeshark.engine.gameplay import GameEngine

from tests.skill_case import PASS, YES, Router, SkillCase, option


class FuyouTests(SkillCase):
    def test_the_hero_cannot_be_named_by_a_dismantlement_though_a_theft_may(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "dismantle", "steal")
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(engine.card_targets("AI1", "dismantle"), ())
        self.assertEqual(engine.card_targets("AI1", "steal"), ("P1",))
        self.assertEqual([action.split(":card:")[0] for action in self.action_ids(engine, seat="AI1")], ["play:steal"])
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        dismantle = self.give(engine, "AI1", "dismantle")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        self.drive(engine, engine.use_card("AI1", dismantle, ("P1",)), Router())  # aimed at it all the same
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.lines(engine, mark), ["关羽使用【过河拆桥】。", "无懈响应链结束，当前目标的锦囊效果生效。",
                                                    "沙漠蜻蜓不能成为【过河拆桥】的目标。"])

    def test_in_sand_hide_the_hero_cannot_be_named_by_a_theft_either(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "steal")
        engine.set_state("P1", "sand_hide", True)
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(engine.card_targets("AI1", "steal"), ())
        self.assertEqual(self.action_ids(engine, seat="AI1"), [])


class LiushaTests(SkillCase):
    def hidden_with_a_spade_sand(self) -> tuple[GameEngine, str]:
        """沙漠蜻蜓 ends a turn of its own without damage, laying its spade 杀 as a 沙: it is in 沙隐.
        The card, and the game."""
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        spade = self.give(engine, "P1", "sha", suit="spades")[0]
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.fired(engine, "turn_ended", "P1",
                   Router({"liusha": YES, "liusha:put": lambda request: option(request, value=spade)}))
        self.assertTrue(engine.in_state("P1", "sand_hide"))
        return engine, spade

    def the_sand(self, request: DecisionRequest) -> str:
        """The option that answers with the sand: what 流沙 offers where a 闪 or a 杀 is asked for."""
        return next(item.choice_id for item in request.options if item.choice_id.startswith("liusha:"))

    def test_at_the_end_of_a_turn_without_damage_a_card_may_be_laid_as_sand_and_the_hero_hides(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        tao, _ = self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"liusha": YES, "liusha:put": lambda request: option(request, value=tao)})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "liusha"), ("P1", "liusha:put")])
        self.assertEqual(self.kinds(engine, "P1"), ["shan"])
        self.assertEqual(self.pile_kinds(engine, "P1", "sand"), ["tao"])
        self.assertTrue(engine.in_state("P1", "sand_hide"))
        self.told(engine, mark, "沙漠蜻蜓发动流沙，将【桃】（hearts:3）置于武将牌上方，称为【沙】。",
                  "沙漠蜻蜓发动流沙，本回合没有造成伤害，进入【沙隐】状态。")
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        route = Router({"liusha": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "liusha")])
        self.assertEqual(self.hand_count(engine, "P1"), 2)                 # no sand laid ...
        self.assertTrue(engine.in_state("P1", "sand_hide"))                # ... and hidden all the same

    def test_damage_dealt_in_the_turn_ends_the_hiding_and_three_sands_are_the_most(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        tao, shan = self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.fired(engine, "turn_ended", "P1",
                   Router({"liusha": YES, "liusha:put": lambda request: option(request, value=tao)}))
        self.assertTrue(engine.in_state("P1", "sand_hide"))
        self.harm(engine, "P1", "AI1", 1, Router())
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1",
                   Router({"liusha": YES, "liusha:put": lambda request: option(request, value=shan)}))
        self.assertEqual(self.pile_kinds(engine, "P1", "sand"), ["tao", "shan"])
        self.assertFalse(engine.in_state("P1", "sand_hide"))
        self.told(engine, mark, "沙漠蜻蜓发动流沙，将【闪】（hearts:2）置于武将牌上方，称为【沙】。",
                  "沙漠蜻蜓发动流沙，本回合造成了伤害，不再是【沙隐】状态。")
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        sands = self.give(engine, "P1", "tao", "tao", "tao")                 # what three turns of 流沙 leave
        self.drive(engine, engine.to_pile("P1", "sand", sands), Router())
        route = Router({"liusha": YES})
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [])                            # three already: no fourth is asked for
        self.assertEqual(len(self.pile(engine, "P1", "sand")), 3)
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(self.lines(engine, mark), ["沙漠蜻蜓发动流沙，本回合没有造成伤害，进入【沙隐】状态。"])

    def test_hidden_the_hero_answers_with_a_sand_of_its_suit_as_a_shan_or_a_sha(self) -> None:
        engine, spade = self.hidden_with_a_spade_sand()
        self.give(engine, "AI1", "sha", suit="spades")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"flash": self.the_sand})
        self.acted(engine, "play:kill", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "flash")])
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.zone(engine, spade), "discard_pile")           # the sand was played as the 闪
        self.told(engine, mark, "【杀】已锁定沙漠蜻蜓为实际目标。", "沙漠蜻蜓发动【流沙】，以此牌当【闪】打出。")
        engine, _ = self.hidden_with_a_spade_sand()
        self.give(engine, "AI1", "sha", suit="hearts")                       # another suit: the sand stands for nothing
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"shayu": PASS})
        self.acted(engine, "play:kill", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "shayu")])               # asked of 沙狱 only: no 闪 was there to offer
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.pile_kinds(engine, "P1", "sand"), ["sha"])
        engine, _ = self.hidden_with_a_spade_sand()
        self.give(engine, "AI1", "barbarians", suit="spades")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": self.the_sand})
        self.acted(engine, "play:barbarians", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "duel_kill")])
        self.assertEqual(self.hp(engine, "P1"), 3)                           # the sand was played as the 杀
        self.assertEqual(self.pile(engine, "P1", "sand"), ())
        self.told(engine, mark, "关羽使用【南蛮入侵】。", "沙漠蜻蜓发动【流沙】，以此牌当【杀】打出。",
                  "沙漠蜻蜓为南蛮入侵打出【杀】。")


class ShayuTests(SkillCase):
    def test_all_the_sand_is_thrown_away_and_the_damage_is_prevented(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        sands = self.give(engine, "P1", "tao", "tao")                       # what two turns of 流沙 leave
        self.drive(engine, engine.to_pile("P1", "sand", sands), Router())
        mark = len(self.texts(engine))
        route = Router({"shayu": YES})
        self.assertTrue(self.harm(engine, "AI1", "P1", 2, route))
        self.assertEqual(self.asked(route), [("P1", "shayu")])
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.pile(engine, "P1", "sand"), ())
        self.assertTrue(engine.spent("P1", "shayu"))
        self.assertEqual(self.lines(engine, mark), ["沙漠蜻蜓发动沙狱，弃置2张【沙】，防止这次伤害。",
                                                    "沙漠蜻蜓弃置：【桃】、【桃】。"])      # the discard is public (2026-12-13)

    def test_nothing_is_asked_without_sand_a_refusal_costs_nothing_and_it_happens_once_a_game(self) -> None:
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        route = Router({"shayu": YES})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [])                             # no sand: nothing to throw away
        self.assertEqual(self.hp(engine, "P1"), 2)
        engine = self.scene(("flygon", "guanyu"))
        self.clear_hand(engine)
        sand = self.give(engine, "P1", "tao")[0]
        self.drive(engine, engine.to_pile("P1", "sand", sand), Router())
        route = Router({"shayu": PASS})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [("P1", "shayu")])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.pile(engine, "P1", "sand"), (sand,))         # kept
        self.assertFalse(engine.spent("P1", "shayu"))
        self.assertTrue(self.harm(engine, "AI1", "P1", 1, Router({"shayu": YES})))  # used at last
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.drive(engine, engine.to_pile("P1", "sand", self.give(engine, "P1", "tao")), Router())
        route = Router({"shayu": YES})
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual(self.asked(route), [])                             # once a game
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.lines(engine, mark), ["沙漠蜻蜓受到关羽造成的1点技能伤害，体力降至1。"])
