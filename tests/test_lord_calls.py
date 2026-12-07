"""A lord's call for help is the lord's to make.

Hujia (护驾) and Jijiang (激将) ask the other seats of the lord's faction to answer with a card.  The lord
decides to call without knowing whether anyone can.  Upstream offered the call only when a seat of the
faction held the card in a hand the lord cannot see, so the presence of the option told the lord a
hidden fact.  The call is now offered on the lord's own merits, and whoever has nothing to give is passed
over in silence.  A call in the play phase that nobody answers is not made again in that phase.
"""
from __future__ import annotations

import unittest

from pokeshark.data.cards import CARD_BY_ID
from pokeshark.data.modes import Identity
from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.kinds import KillReason
from pokeshark.engine.state import Visibility
from tests.test_stage2_rules import make_engine, put_hand, run_generator, set_hero


def lord_table(hero_id: str, helpers: tuple[str, str]) -> GameEngine:
    """A five-player game at the human lord's play phase.  AI1 and AI2 are of the lord's faction, AI3 and AI4
    are not (吴 and 群 for a lord of 魏 or 蜀)."""
    engine = make_engine("five_player_identity", hero_id, identity=Identity.LORD)
    for seat, helper in zip(("AI1", "AI2", "AI3", "AI4"), (*helpers, "sunquan", "lvbu")):
        set_hero(engine, seat, helper)
    return engine


def take_out(engine: GameEngine, player_id: str, *kinds: str) -> None:
    """Move every card of ``kinds`` from a seat's hand and equipment to the discard pile."""
    player = engine._player(player_id)
    for zone_id in (player.hand_zone_id, player.equipment_zone_id):
        for card_id in tuple(engine.state.zones[zone_id].card_ids):
            if CARD_BY_ID[engine.state.cards[card_id].definition_id].kind_id in kinds:
                engine._move(card_id, "discard_pile", owner_id=None, controller_id=None,
                             visibility=Visibility.PUBLIC)


def offered(engine: GameEngine) -> tuple | None:
    """The prompt the engine waits with: its kind and the ids of its options; None when it waits with none."""
    request = engine.pending_request
    return None if request is None else (request.kind, tuple(option.choice_id for option in request.options))


def two_tables(hero_id: str, helpers: tuple[str, str], kind: str, away: tuple[str, ...]):
    """One position in two copies that differ only in whether the seat AI1 holds a card of ``kind``.
    The lord and both helpers have nothing of ``away`` (so nobody can answer out of their own hand)."""
    tables = []
    for holds in (True, False):
        engine = lord_table(hero_id, helpers)
        for seat in ("P1", "AI1", "AI2"):
            take_out(engine, seat, *away)
        if holds:
            put_hand(engine, "AI1", kind)
        tables.append(engine)
    return tables


class HujiaTests(unittest.TestCase):
    AWAY = ("shan", "bagua_formation")

    def tables(self):
        return two_tables("caocao", ("xiahoudun", "zhangliao"), "shan", self.AWAY)

    def ask_for_a_dodge(self, engine: GameEngine) -> None:
        engine._drive(engine._ask_flash("P1", "AI1", None))

    def test_the_lord_is_asked_to_dodge_the_same_way_whatever_the_wei_seats_hold(self) -> None:
        with_card, without_card = self.tables()
        for engine in (with_card, without_card):
            self.ask_for_a_dodge(engine)
        self.assertEqual(offered(with_card), ("flash", ("pass", "hujia")))
        self.assertEqual(offered(with_card), offered(without_card),
                         "whether a Wei seat holds a Dodge is hidden from the lord")

    def test_a_call_nobody_answers_costs_the_lord_nothing(self) -> None:
        _with_card, engine = self.tables()
        self.ask_for_a_dodge(engine)
        self.assertEqual(offered(engine), ("flash", ("pass", "hujia")))
        engine.answer_prompt("hujia")
        self.assertTrue(any("护驾无人提供" in log.text for log in engine.logs))
        self.assertIsNone(offered(engine), "nothing is left to answer with, so the lord is not asked again")
        self.assertEqual(engine._player("P1").hp, engine._player("P1").max_hp, "calling is not being hit")

    def test_a_call_that_is_answered_plays_the_dodge_as_before(self) -> None:
        engine, _without_card = self.tables()
        self.ask_for_a_dodge(engine)
        engine.answer_prompt("hujia")
        self.assertTrue(any("提供【闪】" in log.text for log in engine.logs))
        self.assertEqual(engine._player("AI1").hp, engine._player("AI1").max_hp)
        self.assertEqual(offered(engine), None)

    def test_no_call_without_the_skill_or_outside_five_players(self) -> None:
        engine = lord_table("liubei", ("xiahoudun", "zhangliao"))        # a lord of 蜀 has no Hujia
        take_out(engine, "P1", *self.AWAY)
        put_hand(engine, "P1", "shan")
        put_hand(engine, "AI1", "shan")
        self.ask_for_a_dodge(engine)
        self.assertNotIn("hujia", offered(engine)[1])
        for mode in ("duel", "two_heroes"):
            with self.subTest(mode=mode):
                engine = make_engine(mode, "caocao")
                take_out(engine, "P1", *self.AWAY)
                put_hand(engine, "P1", "shan")
                self.ask_for_a_dodge(engine)
                self.assertNotIn("hujia", offered(engine)[1])


class JijiangTests(unittest.TestCase):
    AWAY = ("sha", "serpent_spear", "crossbow")

    def tables(self):
        return two_tables("liubei", ("guanyu", "zhangfei"), "sha", self.AWAY)

    def calls(self, engine: GameEngine) -> tuple[str, ...]:
        return tuple(action.action_id for action in engine.available_actions("P1")
                     if action.intent.skill_id == "jijiang")

    def ask_for_a_kill(self, engine: GameEngine) -> None:
        engine._drive(engine._ask_kill_response("P1", KillReason.DUEL, "AI1"))

    def test_the_lord_is_asked_for_a_kill_the_same_way_whatever_the_shu_seats_hold(self) -> None:
        with_card, without_card = self.tables()
        for engine in (with_card, without_card):
            self.ask_for_a_kill(engine)
        self.assertEqual(offered(with_card), ("duel_kill", ("pass", "jijiang")))
        self.assertEqual(offered(with_card), offered(without_card),
                         "whether a Shu seat holds a Kill is hidden from the lord")

    def test_the_lord_may_call_in_their_play_phase_whatever_the_shu_seats_hold(self) -> None:
        with_card, without_card = self.tables()
        self.assertEqual(self.calls(with_card), ("skill:jijiang:AI1", "skill:jijiang:AI4"))
        self.assertEqual(self.calls(with_card), self.calls(without_card))

    def test_a_call_nobody_answers_is_not_made_again_in_that_play_phase(self) -> None:
        _with_card, engine = self.tables()
        self.assertIn("skill:jijiang:AI1", self.calls(engine))
        engine.submit_action(ActionIntent("P1", skill_id="jijiang", target_ids=("AI1",)))
        self.assertTrue(any("激将无人提供" in log.text for log in engine.logs))
        self.assertEqual(self.calls(engine), ())
        # the lord's Kill for the turn was not spent by the failed call
        put_hand(engine, "P1", "sha")
        self.assertTrue(any(action.action_id.startswith("play:kill:") for action in engine.available_actions("P1")))
        # and the call comes back with the lord's next turn
        run_generator(engine, engine._start_turn(engine._player("P1")))
        self.assertNotIn(("P1", "jijiang"), engine._used_skill_this_play)

    def test_no_call_without_the_skill_or_outside_five_players(self) -> None:
        engine = lord_table("caocao", ("guanyu", "zhangfei"))           # a lord of 魏 has no Jijiang
        take_out(engine, "P1", *self.AWAY)
        put_hand(engine, "P1", "sha")
        self.ask_for_a_kill(engine)
        self.assertNotIn("jijiang", offered(engine)[1])
        for mode in ("duel", "two_heroes"):
            with self.subTest(mode=mode):
                engine = make_engine(mode, "liubei")
                put_hand(engine, "P1", "sha")
                self.ask_for_a_kill(engine)
                self.assertNotIn("jijiang", offered(engine)[1])


if __name__ == "__main__":
    unittest.main()
