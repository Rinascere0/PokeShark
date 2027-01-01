"""The skills of 修缮老头 (conkeldurr): 全力."""

from __future__ import annotations

from tests.skill_case import SEATS, Router, SkillCase

DUEL = ("conkeldurr", "caocao")
FIVE = ("conkeldurr", "caocao", "simayi", "guanyu", "lvbu")


class QuanliTests(SkillCase):
    def test_every_damage_card_of_the_hand_is_a_kill(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        duel, arrows, barbarians, tao = self.give(engine, "P1", "duel", "arrows", "barbarians", "tao")
        ids = self.action_ids(engine)
        for card in (duel, arrows, barbarians):
            self.assertEqual(engine.card_is("P1", card), "sha")
            self.assertIn(f"play:kill:{card}:AI1", ids)
        self.assertEqual(engine.card_is("P1", tao), "tao")
        self.assertFalse([item for item in ids if item.startswith(("play:duel:", "play:arrows:", "play:barbarians:"))])

    def test_a_damage_card_used_as_a_kill_is_the_kill_of_the_turn(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        duel, = self.give(engine, "P1", "duel", suit="diamonds")
        self.give(engine, "P1", "sha", "tao")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, f"play:kill:{duel}:AI1")
        self.assertEqual(self.zone(engine, duel), "discard_pile")
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "tao"])
        # the trick went as the one 杀; the hand's own 杀 is the extra one the skill grants
        self.assertTrue([item for item in self.action_ids(engine) if item.startswith("play:kill")])
        self.told(engine, mark, "使用【杀】", "已锁定曹操为实际目标", "2点杀伤害")

    def test_a_red_kill_of_the_hero_deals_two_and_other_kills_deal_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="hearts")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.told(engine, mark, "曹操受到修缮老头造成的2点杀伤害，体力降至2")
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        self.clear_hand(engine, "AI1")
        self.acted(engine, "play:kill")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        engine = self.scene(("caocao", "conkeldurr"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="hearts")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill")                              # the skill is the hero's own, not the 杀's
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "曹操使用【杀】", "修缮老头受到曹操造成的1点杀伤害，体力降至3")

    def _drive_once(self, engine, prefix: str) -> None:
        """One action is resolved and the engine stops at the next request: what follows is not answered, for
        answering it would play the turns that come after on their own, and the test pins the blow alone."""
        action = next(item for item in engine.available_actions("P1") if item.action_id.startswith(prefix))
        engine._generator = engine._resolve_intent(action.intent)
        engine._drive(engine._generator)

    def _spear_scene(self, first_suit: str, second_suit: str) -> tuple:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.equip(engine, "P1", "serpent_spear")
        first, = self.give(engine, "P1", "sha", suit=first_suit)
        second, = self.give(engine, "P1", "sha", suit=second_suit)
        self.clear_hand(engine, "AI1")
        return engine, first, second

    def test_a_spear_kill_of_two_red_cards_is_the_raised_one(self) -> None:
        engine, first, second = self._spear_scene("hearts", "diamonds")
        mark = len(self.texts(engine))
        self._drive_once(engine, f"skill:serpent_spear:{first}:{second}:")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.told(engine, mark, "修缮老头发动丈八蛇矛", "曹操受到修缮老头造成的2点杀伤害，体力降至2")

    def test_a_spear_kill_of_a_red_and_a_black_card_has_no_colour(self) -> None:
        engine, first, second = self._spear_scene("hearts", "clubs")
        mark = len(self.texts(engine))
        self._drive_once(engine, f"skill:serpent_spear:{first}:{second}:")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "曹操受到修缮老头造成的1点杀伤害，体力降至3")

    def test_a_spear_kill_of_two_black_cards_is_not_raised(self) -> None:
        engine, first, second = self._spear_scene("clubs", "spades")
        mark = len(self.texts(engine))
        self._drive_once(engine, f"skill:serpent_spear:{first}:{second}:")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "曹操受到修缮老头造成的1点杀伤害，体力降至3")

    def test_only_the_first_kill_of_the_turn_is_raised_whatever_it_was(self) -> None:
        engine, first, second = self._spear_scene("hearts", "diamonds")
        self._drive_once(engine, f"skill:serpent_spear:{first}:{second}:")   # the raised one
        self.assertEqual(self.hp(engine, "AI1"), 2)
        engine._player("AI1").hp = 4
        red, = self.give(engine, "P1", "sha", suit="hearts")
        mark = len(self.texts(engine))
        self._drive_once(engine, f"play:kill:{red}:")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "曹操受到修缮老头造成的1点杀伤害，体力降至3")
        engine, _, _ = self._spear_scene("hearts", "diamonds")
        red, = self.give(engine, "P1", "sha", suit="hearts")
        self._drive_once(engine, f"play:kill:{red}:")                        # the raised one
        self.assertEqual(self.hp(engine, "AI1"), 2)
        engine._player("AI1").hp = 4
        first, = self.give(engine, "P1", "sha", suit="hearts")
        second, = self.give(engine, "P1", "sha", suit="diamonds")
        mark = len(self.texts(engine))
        self._drive_once(engine, f"skill:serpent_spear:{first}:{second}:")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "曹操受到修缮老头造成的1点杀伤害，体力降至3")

    def test_a_black_damage_card_reaches_the_seat_across(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        duel, = self.give(engine, "P1", "duel", suit="spades")
        self.give(engine, "P1", "tao")
        self.assertEqual(engine.distance("P1", "AI2"), 2)
        mark = len(self.texts(engine))
        self.acted(engine, f"play:kill:{duel}:AI2")
        self.assertEqual([self.hp(engine, seat) for seat in SEATS], [4, 4, 2, 4, 4])
        self.told(engine, mark, "使用【杀】", "锁定司马懿为实际目标", "1点杀伤害")

    def test_a_black_kill_of_the_hand_reaches_the_seat_across(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        sha, = self.give(engine, "P1", "sha", suit="spades")
        self.give(engine, "P1", "tao")
        self.assertEqual(engine.kill_targets("P1", cost_card_ids=(sha,)), ("AI1", "AI2", "AI4", "AI3"))
        self.acted(engine, f"play:kill:{sha}:AI2")
        self.assertEqual(self.hp(engine, "AI2"), 2)

    def test_two_kills_go_in_a_turn_and_only_the_first_red_one_is_raised(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="hearts")
        self.give(engine, "P1", "sha", suit="diamonds")
        self.give(engine, "P1", "sha", suit="clubs")
        self.clear_hand(engine, "AI1")
        self.acted(engine, "play:kill")                              # the red one: the first of the turn, +1
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.acted(engine, "play:kill")                              # the second red one: ordinary, the extra use
        self.assertEqual(self.hp(engine, "AI1"), 1)
        engine._player("AI1").hp = 4                                 # one more of the hand would show a third if it could
        self.give(engine, "P1", "sha", suit="clubs")
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("play:kill")])

    def test_a_black_kill_reaches_every_seat(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        sha, = self.give(engine, "P1", "sha", suit="spades")
        self.assertEqual(engine.kill_targets("P1", cost_card_ids=(sha,)), ("AI1", "AI2", "AI4", "AI3"))
        red, = self.give(engine, "P1", "sha", suit="hearts")
        self.assertEqual(engine.kill_targets("P1", cost_card_ids=(red,)), ("AI1", "AI3"))
