from __future__ import annotations


import unittest


from pokeshark.engine.observation import make_observation
from pokeshark.engine.random_stream import FixedSeedRandom
from pokeshark.engine.state import (
    CardInstance, ControlType, GamePhase, GameState, PlayerState, Visibility,
    ZoneKind, ZoneState, assert_card_zone_invariant, snapshot_game_state,
)


def sample_state(seed: int = 7123) -> GameState:
    players = [
        PlayerState("p1", 0, ControlType.HUMAN, "caocao", "lord", True, 4, 4,
                    hand_zone_id="p1.hand", equipment_zone_id="p1.equipment", judgment_zone_id="p1.judgment"),
        PlayerState("p2", 1, ControlType.AI, "simayi", "rebel", False, 3, 3,
                    hand_zone_id="p2.hand", equipment_zone_id="p2.equipment", judgment_zone_id="p2.judgment"),
    ]
    zones = {
        "draw": ZoneState("draw", ZoneKind.DRAW_PILE, card_ids=["future_card"]),
        "discard": ZoneState("discard", ZoneKind.DISCARD_PILE),
        "p1.hand": ZoneState("p1.hand", ZoneKind.HAND, "p1", ["p1_card"]),
        "p1.equipment": ZoneState("p1.equipment", ZoneKind.EQUIPMENT, "p1"),
        "p1.judgment": ZoneState("p1.judgment", ZoneKind.JUDGMENT, "p1"),
        "p2.hand": ZoneState("p2.hand", ZoneKind.HAND, "p2", ["p2_card"]),
        "p2.equipment": ZoneState("p2.equipment", ZoneKind.EQUIPMENT, "p2"),
        "p2.judgment": ZoneState("p2.judgment", ZoneKind.JUDGMENT, "p2"),
    }
    cards = {
        card_id: CardInstance(card_id, card_id, zone_id, owner_id=owner, visibility=visibility)
        for card_id, zone_id, owner, visibility in (
            ("future_card", "draw", None, Visibility.HIDDEN),
            ("p1_card", "p1.hand", "p1", Visibility.OWNER_ONLY),
            ("p2_card", "p2.hand", "p2", Visibility.OWNER_ONLY),
        )
    }
    state = GameState("five_player_identity", players, cards, zones, FixedSeedRandom(seed),
                      phase=GamePhase.PLAY, current_player_id="p1", turn_number=1)
    assert_card_zone_invariant(state)
    return state


class DeterministicRandomTests(unittest.TestCase):
    def test_same_seed_reproduces_shuffle_and_checkpoint(self) -> None:
        original = list(range(108))
        first = original.copy()
        second = original.copy()
        stream_a = FixedSeedRandom(0x12345678)
        stream_b = FixedSeedRandom(0x12345678)
        stream_a.shuffle(first)
        stream_b.shuffle(second)
        self.assertEqual(first, second)

        checkpoint = stream_a.snapshot()
        expected = [stream_a.randbelow(13) for _ in range(8)]
        resumed = FixedSeedRandom.restore(checkpoint)
        self.assertEqual([resumed.randbelow(13) for _ in range(8)], expected)
        self.assertNotEqual(first, original)


class StateAndObservationTests(unittest.TestCase):
    def test_snapshot_is_immutable_and_contains_true_state(self) -> None:
        state = sample_state()
        snapshot = snapshot_game_state(state)
        self.assertEqual(snapshot.players[0].identity, "lord")
        self.assertEqual(snapshot.random_state.seed, 7123)
        self.assertEqual(snapshot.players[0].hp, 4)
        state.players[0].hp = 2
        self.assertEqual(snapshot.players[0].hp, 4)
        with self.assertRaises((AttributeError, TypeError)):
            snapshot.turn_number = 8

    def test_observation_hides_other_hands_identity_seed_and_future_order(self) -> None:
        state = sample_state()
        view = make_observation(state, "p1")
        p1, p2 = view.players
        self.assertEqual(p1.identity, "lord")
        self.assertEqual(p1.own_hand_card_ids, ("p1_card",))
        self.assertIsNone(p2.identity)
        self.assertEqual(p2.hand_count, 1)
        self.assertIsNone(p2.own_hand_card_ids)
        self.assertEqual(view.draw_pile_count, 1)
        self.assertNotIn("future_card", repr(view))
        self.assertNotIn("7123", repr(view))
        self.assertNotIn("random_stream", view.__dataclass_fields__)

    def test_public_identity_setting_and_death_visibility_are_projected(self) -> None:
        state = sample_state()
        state.players[1].identity_public = True
        self.assertEqual(make_observation(state, "p1").players[1].identity, "rebel")
        state.players[1].identity_public = False
        state.players[1].alive = False
        self.assertEqual(make_observation(state, "p1").players[1].identity, "rebel")

    def test_duplicate_or_missing_zone_reference_fails(self) -> None:
        state = sample_state()
        state.zones["discard"].card_ids.append("p1_card")
        with self.assertRaises(ValueError):
            assert_card_zone_invariant(state)