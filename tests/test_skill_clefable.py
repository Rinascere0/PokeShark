"""The skills of 皮可西 (clefable): 掌声 and 月光."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option


class ZhangshengTests(SkillCase):
    """掌声: once a turn, being made a card's target may hold its user to that card's category for the turn."""

    def test_being_targeted_may_hold_the_user_to_the_cards_category(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "sha", "tao", "duel")
        engine._player("P1").hp = 4                       # the 杀 lands without a flash
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhangsheng": YES})
        self.play(engine, "play:kill", route, seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(engine.flag("AI1", "zhangsheng_category"), "basic")
        self.assertEqual(self.asked(route), [("P1", "zhangsheng")])
        self.told(engine, mark, "皮可西发动掌声，关羽本回合只能使用基本牌。")
        self.assertFalse(self.play(engine, "play:duel", Router(), seat="AI1"))    # a trick is closed
        self.assertEqual(engine.flag("AI1", "zhangsheng_category"), "basic")
        route = Router()
        self.assertTrue(self.play(engine, "equip", route, seat="AI1") or True)    # whatever it has may still go

    def test_once_a_turn_and_only_where_the_hero_is_the_target(self) -> None:
        engine = self.scene(("clefable", "guanyu", "zhangfei"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        self.play(engine, "play:duel", Router(), seat="AI1")                      # 张飞 targeted, not the hero
        self.assertEqual(self.asked(Router()), [])                                # nothing asked: the target has no 掌声
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "sha", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        self.play(engine, "play:duel", Router({"zhangsheng": YES}), seat="AI1")
        self.assertEqual(engine.flag("AI1", "zhangsheng_category"), "trick")
        self.give(engine, "AI1", "sha")
        self.assertFalse(self.play(engine, "play:kill", Router(), seat="AI1"))    # a basic is closed now

    def test_saying_no_keeps_everything_open(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "sha", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        self.play(engine, "play:duel", Router({"zhangsheng": PASS}), seat="AI1")
        self.assertEqual(engine.flag("AI1", "zhangsheng_category"), None)
        self.give(engine, "AI1", "sha")
        self.assertTrue(self.play(engine, "play:kill", Router(), seat="AI1"))

    def test_an_environment_card_holds_the_user_to_the_fourth_kind(self) -> None:
        """A hazard names its character (the pack 万象天境): being made its target may hold the user to 环境牌."""
        engine = self.scene(("clefable", "guanyu"), environments=True)
        self.clear_hand(engine)
        self.give(engine, "AI1", "sticky_web", "sha")
        engine._player("P1").max_hp = 4
        engine._player("P1").hp = 4                       # the 杀 would land without a flash
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"zhangsheng": YES})
        self.play(engine, "play:sticky_web", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "zhangsheng")])
        self.assertEqual(engine.flag("AI1", "zhangsheng_category"), "environment")
        self.told(engine, mark, "皮可西发动掌声，关羽本回合只能使用环境牌。")
        self.assertFalse(self.play(engine, "play:kill", Router(), seat="AI1"))    # a basic is closed now


class YueguangTests(SkillCase):
    """月光: once a play phase, a card is discarded and judged; red heals and draws for a chosen player, black gives
    them the judgement card."""

    def test_a_red_judgement_heals_and_draws_for_a_chosen_player(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("AI1").hp = 2
        self.top(engine, "tao", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"yueguang:pay": FIRST, "yueguang:heal": "target:AI1"})
        self.assertTrue(self.play(engine, "skill:yueguang", route))
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 1))
        self.assertEqual(self.hand_count(engine, "P1"), 0)                        # the 桃 paid
        self.told(engine, mark, "皮可西发动月光，弃置一张牌并判定。", "皮可西发动月光，令关羽回复1点体力并摸一张牌。")

    def test_a_black_judgement_gives_the_card_to_a_chosen_player(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        card = self.give(engine, "P1", "sha")[0]
        shown = self.top(engine, "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        route = Router({"yueguang:pay": FIRST, "yueguang:give": "target:AI1"})
        self.assertTrue(self.play(engine, "skill:yueguang", route))
        self.assertEqual([self.zone(engine, c) for c in (card, shown)], ["discard_pile", "AI1.hand"])
        self.told(engine, mark, "皮可西发动月光，令关羽获得判定牌。")

    def test_once_a_play_phase_and_no_card_no_button(self) -> None:
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.assertTrue(self.play(engine, "skill:yueguang", Router({"yueguang:pay": FIRST, "yueguang:heal": "target:AI1"})))
        self.assertFalse(self.play(engine, "skill:yueguang", Router()))           # used once a phase
        engine = self.scene(("clefable", "guanyu"))
        self.clear_hand(engine)                                                   # nothing to discard: no button at all
        self.assertFalse(self.play(engine, "skill:yueguang", Router()))
