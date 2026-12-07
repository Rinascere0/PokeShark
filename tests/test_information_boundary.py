"""Only the hidden truth of the other seats changes: what a seat sees stays the same, to the letter.

Two tables are laid out alike and answered alike, so they are one game.  At every stop the cards in the
other seats' hands, the order of the pile and the identities not shown are changed in one of the two;
the view and the events of every seat must still be equal.  The truth is put back before the game goes
on, and the two games have to end alike, which would show a restore that missed something.
"""
from __future__ import annotations

import unittest

from pokeshark.engine.state import snapshot_game_state
from pokeshark.table import Table, TableSetup, fingerprint
from tests.scripted_player import ScriptedPlayer

MODES = ("duel", "two_heroes", "five_player_identity")
SEED = 20261207


class HiddenTruth:
    """The part of a game ``viewer`` cannot see: changed, then put back exactly."""

    def __init__(self, table: Table, viewer: str) -> None:
        self.state = table._engine.state
        self.viewer = viewer
        self.hands = [player.hand_zone_id for player in self.state.players if player.player_id != viewer]
        self.kept = None

    def change(self) -> None:
        state = self.state
        pile = state.zones["draw_pile"].card_ids
        self.kept = ([(zone_id, list(state.zones[zone_id].card_ids)) for zone_id in (*self.hands, "draw_pile")],
                     [(card.card_id, card.zone_id, card.owner_id, card.controller_id, card.visibility)
                      for card in state.cards.values()],
                     [player.identity for player in state.players])
        # a card of every other hand trades places with one of the pile, and the pile turns around
        taken = 0
        for zone_id in self.hands:
            hand = state.zones[zone_id].card_ids
            if hand and taken + 1 < len(pile):
                self._swap(hand[0], pile[taken])
                taken += 1
        pile.reverse()
        # the identities that are not shown move one seat along
        secret = [player for player in state.players
                  if player.player_id != self.viewer and player.identity is not None
                  and not player.identity_public and player.alive]
        identities = [player.identity for player in secret]
        for index, player in enumerate(secret):
            player.identity = identities[(index + 1) % len(identities)]

    def _swap(self, first: str, second: str) -> None:
        for zone in self.state.zones.values():
            zone.card_ids[:] = [second if card_id == first else first if card_id == second else card_id
                                for card_id in zone.card_ids]
        card, other = self.state.cards[first], self.state.cards[second]
        (card.zone_id, other.zone_id) = (other.zone_id, card.zone_id)
        (card.owner_id, other.owner_id) = (other.owner_id, card.owner_id)
        (card.controller_id, other.controller_id) = (other.controller_id, card.controller_id)
        (card.visibility, other.visibility) = (other.visibility, card.visibility)

    def restore(self) -> None:
        zones, cards, identities = self.kept
        for zone_id, card_ids in zones:
            self.state.zones[zone_id].card_ids[:] = card_ids
        for card_id, zone_id, owner_id, controller_id, visibility in cards:
            card = self.state.cards[card_id]
            card.zone_id, card.owner_id, card.controller_id, card.visibility = zone_id, owner_id, controller_id, visibility
        for player, identity in zip(self.state.players, identities):
            player.identity = identity


class InformationBoundaryTests(unittest.TestCase):
    def test_changing_only_what_others_hide_leaves_every_view_and_every_event_the_same(self) -> None:
        for mode in MODES:
            for seed in (SEED, SEED + 1):
                with self.subTest(mode=mode, seed=seed):
                    mine = Table(TableSetup(mode=mode, seed=seed))
                    theirs = Table(TableSetup(mode=mode, seed=seed))
                    player = ScriptedPlayer(seed=seed)
                    here, there = mine.start(), theirs.start()
                    stops = 0
                    while here.request is not None:
                        self.assertEqual((there.request, there.result), (here.request, here.result))
                        for seat in mine.seats:
                            hidden = HiddenTruth(theirs, seat)
                            hidden.change()
                            self.assertEqual(theirs.view(seat), mine.view(seat), f"{seat}'s view changed")
                            self.assertEqual(theirs.events(seat), mine.events(seat), f"{seat}'s events changed")
                            hidden.restore()
                            self.assertEqual(snapshot_game_state(theirs._engine.state),
                                             snapshot_game_state(mine._engine.state), "the truth was not put back")
                        stops += 1
                        answer = player.decide(here.request)
                        here = mine.step(here.request.id, answer)
                        there = theirs.step(there.request.id, answer)
                    self.assertEqual(fingerprint(theirs), fingerprint(mine))
                    self.assertGreater(stops, 0)


if __name__ == "__main__":
    unittest.main()
