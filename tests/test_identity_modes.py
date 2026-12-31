"""The identity games -- the five-player one and, since the eight-player mode, the eight-player one: what the mode
lays, who wins when whom dies, and what the computer believes of the seats it cannot see.  The deal and the victories
of the five-player game were pinned in ``test_stage2_rules`` as they were written; this module holds the eight-player
mode beside it and the beliefs both share."""

from __future__ import annotations

import collections
import unittest

from pokeshark.data.modes import Identity, MODE_BY_ID
from pokeshark.engine.ai_beliefs import role_priors
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.engine.state import Visibility
from pokeshark.table import Table, TableSetup


class PassAI:
    """A seat that plays nothing: the engine's own prompts answer themselves by their first option."""

    def choose_action(self, view, actions):
        return None

    def choose_option(self, view, request):
        return None


EIGHT = "eight_player_identity"
TWO_HEROES = "two_heroes"


def eight_engine(player_identity: Identity | None = None, seed: int = 917) -> GameEngine:
    roster = resolve_roster(mode_id=EIGHT, player_hero_id="caocao",
                            player_identity=player_identity, seed=seed)
    return GameEngine(create_match(roster), ai=PassAI())


class EightPlayerDealTests(unittest.TestCase):
    def test_the_deal_lays_one_lord_two_loyalists_four_rebels_and_a_turncoat(self) -> None:
        roster = resolve_roster(mode_id=EIGHT, player_hero_id="caocao", seed=481516)
        self.assertEqual(len(roster.hero_ids), 8)
        self.assertEqual(len(set(roster.hero_ids)), 8)          # eight distinct heroes of the pool
        engine = GameEngine(create_match(roster))
        self.assertEqual(collections.Counter(player.identity for player in engine.state.players),
                         {Identity.LORD.value: 1, Identity.LOYALIST.value: 2,
                          Identity.REBEL.value: 4, Identity.TURNCOAT.value: 1})
        lord = next(player for player in engine.state.players if player.identity == Identity.LORD.value)
        self.assertTrue(lord.identity_public)
        self.assertTrue(all(player.identity_public == (player.identity == Identity.LORD.value)
                            for player in engine.state.players))
        self.assertEqual(engine.state.current_player_id, lord.player_id)   # the lord opens
        from pokeshark.data.heroes import HERO_BY_ID
        self.assertEqual(lord.max_hp, HERO_BY_ID[lord.hero_id].base_hp + 1)   # one more as the lord
        self.assertTrue(all(player.max_hp == player.hp for player in engine.state.players))
        self.assertTrue(all(len(engine._zone(player.hand_zone_id).card_ids) == 4
                            for player in engine.state.players))
        self.assertNotEqual([player.player_id for player in engine.state.players],
                            ["P1", "AI1", "AI2", "AI3", "AI4", "AI5", "AI6", "AI7"])   # the seating is dealt

    def test_the_player_may_take_any_role_and_the_rest_is_dealt(self) -> None:
        for identity in Identity:
            with self.subTest(identity=identity.value):
                engine = eight_engine(player_identity=identity)
                mine = engine._player("P1")
                self.assertEqual(mine.identity, identity.value)
                counts = collections.Counter(player.identity for player in engine.state.players)
                self.assertEqual(counts, {Identity.LORD.value: 1, Identity.LOYALIST.value: 2,
                                          Identity.REBEL.value: 4, Identity.TURNCOAT.value: 1})

    def test_an_identity_in_a_mode_without_ones_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Table(TableSetup(mode="duel", difficulty="simple", hero="caocao",
                             identity="lord", seed=1))
        with self.assertRaises(ValueError):
            Table(TableSetup(mode=EIGHT, difficulty="simple", hero="caocao",
                             identity="minion", seed=1))


def _with_identities(engine: GameEngine, identities: dict[str, str]) -> GameEngine:
    for player in engine.state.players:
        player.identity = identities[player.player_id]
        player.identity_public = player.identity == Identity.LORD.value
    return engine


def _seats_of(engine: GameEngine, identity: str) -> list[str]:
    return [player.player_id for player in engine.state.players if player.identity == identity]


class EightPlayerVictoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = eight_engine()
        self.state = self.engine.state
        by_canonical = ["P1", "AI1", "AI2", "AI3", "AI4", "AI5", "AI6", "AI7"]
        roles = (Identity.LORD.value, Identity.LOYALIST.value, Identity.LOYALIST.value,
                 Identity.REBEL.value, Identity.REBEL.value, Identity.REBEL.value,
                 Identity.REBEL.value, Identity.TURNCOAT.value)
        _with_identities(self.engine, dict(zip(by_canonical, roles, strict=True)))

    def test_the_lords_side_wins_when_the_rebels_and_the_turncoat_are_gone(self) -> None:
        for seat in _seats_of(self.engine, Identity.REBEL.value):
            self.engine._kill_player(seat, None)
            self.assertIsNone(self.state.result, seat)          # the turncoat still waits
        turncoat = _seats_of(self.engine, Identity.TURNCOAT.value)[0]
        self.engine._kill_player(turncoat, None)
        self.assertEqual(self.state.result, "lord_side_win")

    def test_the_rebels_win_when_the_lord_falls_while_rebels_live(self) -> None:
        lord = _seats_of(self.engine, Identity.LORD.value)[0]
        self.engine._kill_player(lord, None)
        self.assertEqual(self.state.result, "rebel_side_win")

    def test_the_turncoat_wins_only_alone(self) -> None:
        lord = _seats_of(self.engine, Identity.LORD.value)[0]
        rebels = _seats_of(self.engine, Identity.REBEL.value)
        loyalists = _seats_of(self.engine, Identity.LOYALIST.value)
        for seat in rebels[:3] + loyalists:
            self.engine._kill_player(seat, None)
        self.assertIsNone(self.state.result)                   # lord, one rebel, turncoat alive: nothing yet
        self.engine._kill_player(rebels[3], None)
        self.assertIsNone(self.state.result)                   # the turncoat waits for the lord to fall
        self.engine._kill_player(lord, None)
        self.assertEqual(self.state.result, "turncoat_side_win")

    def test_the_players_outcome_reads_the_side_of_the_seat_it_sits_in(self) -> None:
        rebel = eight_engine(player_identity=Identity.REBEL)
        lord = _seats_of(rebel, Identity.LORD.value)[0]
        rebel._kill_player(lord, None)
        self.assertEqual((rebel.state.result, rebel.player_outcome), ("rebel_side_win", "win"))
        loyal = eight_engine(player_identity=Identity.LOYALIST)
        lord = _seats_of(loyal, Identity.LORD.value)[0]
        loyal._kill_player(lord, None)
        self.assertEqual((loyal.state.result, loyal.player_outcome), ("rebel_side_win", "loss"))

    def test_killing_a_rebel_draws_three(self) -> None:
        engine = eight_engine()
        _with_identities(engine, dict(zip(
            ["P1", "AI1", "AI2", "AI3", "AI4", "AI5", "AI6", "AI7"],
            (Identity.LORD.value, Identity.LOYALIST.value, Identity.LOYALIST.value, Identity.REBEL.value,
             Identity.REBEL.value, Identity.REBEL.value, Identity.REBEL.value, Identity.TURNCOAT.value),
            strict=True)))
        rebel = _seats_of(engine, Identity.REBEL.value)[0]
        killer = _seats_of(engine, Identity.LOYALIST.value)[0]
        engine._kill_player(rebel, killer)
        hand = len(engine._zone(engine._player(killer).hand_zone_id).card_ids)
        self.assertEqual(hand, 7)                          # the four it had, three for the rebel
        self.assertTrue(engine.logs[-1].text.endswith("击杀反贼，摸三张牌。"), engine.logs[-1].text)

    def test_the_lord_who_kills_a_loyalist_throws_hand_and_equipment(self) -> None:
        engine = eight_engine()
        _with_identities(engine, dict(zip(
            ["P1", "AI1", "AI2", "AI3", "AI4", "AI5", "AI6", "AI7"],
            (Identity.LORD.value, Identity.LOYALIST.value, Identity.LOYALIST.value, Identity.REBEL.value,
             Identity.REBEL.value, Identity.REBEL.value, Identity.REBEL.value, Identity.TURNCOAT.value),
            strict=True)))
        lord = _seats_of(engine, Identity.LORD.value)[0]
        loyalist = _seats_of(engine, Identity.LOYALIST.value)[1]
        engine._kill_player(loyalist, lord)
        self.assertEqual(len(engine._zone(engine._player(lord).hand_zone_id).card_ids), 0)
        self.assertEqual(len(engine._zone(engine._player(lord).equipment_zone_id).card_ids), 0)
        self.assertIsNone(engine.state.result)


class IdentityPriorsTests(unittest.TestCase):
    def test_the_priors_share_the_roles_that_are_left(self) -> None:
        engine = eight_engine()
        view = engine.observation_for(_seats_of(engine, Identity.LORD.value)[0])
        priors = role_priors(view)
        hidden = [seat for seat, distribution in priors.items() if len(distribution) > 1]
        self.assertEqual(len(hidden), 7)                       # the lord is public; everyone else is not
        for seat in hidden:
            self.assertEqual(priors[seat], {"loyalist": 2 / 7, "rebel": 4 / 7, "turncoat": 1 / 7})

    def test_the_viewer_reads_itself_whole_and_the_rest_by_what_is_left(self) -> None:
        engine = eight_engine()
        view = engine.observation_for(_seats_of(engine, Identity.REBEL.value)[0])
        priors = role_priors(view)
        hidden = [seat for seat, distribution in priors.items() if len(distribution) > 1]
        self.assertEqual(len(hidden), 6)                       # the lord public, the viewer's own known
        for seat in hidden:
            self.assertEqual(priors[seat], {"loyalist": 1 / 3, "rebel": 1 / 2, "turncoat": 1 / 6})

    def test_the_five_player_priors_are_what_they_were(self) -> None:
        engine = GameEngine(create_match(resolve_roster(mode_id="five_player_identity",
                                                        player_hero_id="caocao", seed=481516)), ai=PassAI())
        view = engine.observation_for(_seats_of(engine, Identity.REBEL.value)[0])
        priors = role_priors(view)
        hidden = [seat for seat, distribution in priors.items() if len(distribution) > 1]
        self.assertEqual(len(hidden), 3)
        for seat in hidden:
            self.assertEqual(priors[seat], {"loyalist": 1 / 3, "rebel": 1 / 3, "turncoat": 1 / 3})


class EightPlayerWholeGameTests(unittest.TestCase):
    def test_a_whole_game_comes_to_an_end_by_the_rules_and_replays_to_the_same_end(self) -> None:
        def answer_for(request):
            if request is None:
                return None
            return {"present": {"type": "presented"}, "spectate": {"type": "next"}}.get(
                request.kind, {"type": "auto"})

        def play(setup):
            table = Table(setup)
            table.start()
            while table.pending is not None:
                request = table.pending
                answer = table.computer_answer() if request.kind in ("play", "prompt") else answer_for(request)
                table.step(request.id, answer, seat="P1")
            return table

        setup = TableSetup(mode=EIGHT, difficulty="simple", hero="caocao", seed=20261217)
        table = play(setup)
        self.assertIsNotNone(table.result)
        self.assertEqual(table.result.data().get("end_reason"), "normal")
        again = play(setup)
        self.assertEqual(again.result.data(), table.result.data())
        replayed = Table.replay(table.record)                  # the recorded answers, played again and checked
        self.assertEqual(replayed.result.data(), table.result.data())


class ModeDataTests(unittest.TestCase):
    def test_the_eight_player_mode_is_on_the_form_and_the_lord_skills_of_the_other_modes_stay(self) -> None:
        mode = MODE_BY_ID[EIGHT]
        self.assertEqual((mode.name, mode.player_count, mode.ai_count),
                         ("群雄逐鹿（八人身份）", 8, 7))
        self.assertEqual(mode.identity_options, MODE_BY_ID["five_player_identity"].identity_options)
        self.assertFalse(mode.public_identity)
        self.assertTrue(mode.lord_skills_enabled)              # as the five-player game's

class DoudizhuTests(unittest.TestCase):
    """斗地主 -- the rules the mode `two_heroes` carries since they were replaced (2026-12-16): one landlord over two
    peasants, dealt at random and public; the landlord holds 飞扬 and 跋扈 from the game's start and opens; when one
    peasant dies the other picks one vigour or two cards.  What each part is pinned by is the scene below, not the
    deal: the identities are set by hand so the scene stands whatever the seed dealt."""

    def two_engine(self, seed: int = 4401, *, landlord: str = "P1") -> GameEngine:
        from tests.test_stage2_rules import run_generator
        self.drive = run_generator
        engine = GameEngine(create_match(resolve_roster(mode_id=TWO_HEROES, player_hero_id="caocao", seed=seed)),
                            ai=PassAI())
        roles = {"P1": "peasant", "AI1": "landlord", "AI2": "peasant"}
        roles[landlord] = "landlord"
        if landlord == "P1":
            roles["AI1"] = "peasant"                   # exactly one landlord at the table
        for player in engine.state.players:
            player.identity = roles[player.player_id]
            player.identity_public = True
            # the grant the deal laid on the dealt landlord follows the seat the scene makes the landlord
            player.flags["skills"] = ({"gained": {"feiyang": None, "bahu": None}}
                                      if player.identity == "landlord" else {"gained": {}})
        engine.state.current_player_id = "P1"              # the landlord is P1 here
        return engine

    def test_the_deal_is_one_landlord_over_two_public_peasants_and_the_landlord_opens(self) -> None:
        from pokeshark.data.heroes import HERO_BY_ID
        from pokeshark.engine.skills.rules import skills_of
        engine = GameEngine(create_match(resolve_roster(mode_id=TWO_HEROES, player_hero_id="caocao", seed=481516)),
                            ai=PassAI())
        players = engine.state.players
        self.assertEqual(sum(player.identity == "landlord" for player in players), 1)
        self.assertEqual(sum(player.identity == "peasant" for player in players), 2)
        self.assertTrue(all(player.identity_public for player in players))
        self.assertTrue(all(player.max_hp == HERO_BY_ID[player.hero_id].base_hp
                            + (1 if player.identity == "landlord" else 0) for player in players))
        self.assertTrue(all(len(engine._zone(player.hand_zone_id).card_ids) == 4 for player in players))
        landlord = next(player for player in players if player.identity == "landlord")
        self.assertEqual(engine.state.current_player_id, landlord.player_id)     # the landlord opens
        self.assertEqual(tuple(skills_of(landlord))[-2:], ("feiyang", "bahu"))
        peasant = next(player for player in players if player.identity == "peasant")
        self.assertTrue(all(skill not in skills_of(peasant) for skill in ("feiyang", "bahu")))

    def test_bahu_draws_at_the_preparation_and_allows_a_second_kill(self) -> None:
        engine = self.two_engine()
        player = engine._player("P1")
        hand_before = len(engine._zone(player.hand_zone_id).card_ids)
        engine._drive(engine._start_turn(player))
        self.assertEqual(len(engine._zone(player.hand_zone_id).card_ids), hand_before + 3)   # 跋扈's one, then two
        self.assertTrue(any("【跋扈】额外摸一张牌" in log.text for log in engine.logs))
        self.assertTrue(engine._can_use_kill("P1"))
        engine._kill_uses["P1"] = 1
        self.assertTrue(engine._can_use_kill("P1"))        # 跋扈: a second 杀 in the same play phase
        engine._kill_uses["AI1"] = 1
        self.assertFalse(engine._can_use_kill("AI1"))      # a peasant is where it stops

    def test_feiyang_asks_at_the_judgment_and_clears_it(self) -> None:
        engine = self.two_engine()
        player = engine._player("P1")
        delayed = next(card_id for card_id in engine._zone("draw_pile").card_ids
                       if engine._definition(card_id).kind_id == "indulgence")
        engine._move(delayed, player.judgment_zone_id, owner_id=None, controller_id=None,
                     visibility=Visibility.PUBLIC)
        hand_before = len(engine._zone(player.hand_zone_id).card_ids)
        seen = []

        def answer(request):
            seen.append((request.player_id, request.kind))
            if request.kind == "feiyang":
                return tuple(option.choice_id for option in request.options
                             if option.choice_id.startswith("discard:"))[:2]
            return "pass"

        self.drive(engine, engine._resolve_judgment_zone(player), answer)
        self.assertIn(("P1", "feiyang"), seen)
        self.assertEqual(len(engine._zone(player.judgment_zone_id).card_ids), 0)
        self.assertEqual(len(engine._zone(player.hand_zone_id).card_ids), hand_before - 2)
        self.assertTrue(any("发动【飞扬】" in log.text for log in engine.logs))

    def test_feiyang_passed_leaves_the_judgment_whole(self) -> None:
        engine = self.two_engine()
        player = engine._player("P1")
        delayed = next(card_id for card_id in engine._zone("draw_pile").card_ids
                       if engine._definition(card_id).kind_id == "indulgence")
        engine._move(delayed, player.judgment_zone_id, owner_id=None, controller_id=None,
                     visibility=Visibility.PUBLIC)
        negate = next(card_id for card_id in engine._zone("draw_pile").card_ids
                      if engine._definition(card_id).kind_id == "negate")   # so the window has someone to ask
        engine._move(negate, player.hand_zone_id, owner_id=player.player_id,
                     controller_id=player.player_id, visibility=Visibility.OWNER_ONLY)
        seen = []

        def answer(request):
            seen.append((request.player_id, request.kind))
            return "pass"

        self.drive(engine, engine._resolve_judgment_zone(player), answer)
        self.assertIn(("P1", "feiyang"), seen)
        self.assertIn(("P1", "nullification"), seen)       # the window is asked after the 飞扬 was declined
        self.assertEqual(len(engine._zone(player.judgment_zone_id).card_ids), 0)   # judged and gone either way

    def test_the_peasant_who_is_left_picks_one_vigour_or_two_cards(self) -> None:
        # P1 the peasant who survives: the ask is the person's own, so the scene can answer it
        engine = self.two_engine(landlord="AI1")
        dead, survivor = engine._player("AI2"), engine._player("P1")
        survivor.hp = 2
        self.drive(engine, engine._player_dies(dead.player_id, None),
                   lambda request: "heal" if request.kind == "peasant_aid" else "pass")
        self.assertEqual(survivor.hp, 3)
        self.assertTrue(any("回复1点体力" in log.text for log in engine.logs))

        engine = self.two_engine(landlord="AI1")
        dead, survivor = engine._player("AI2"), engine._player("P1")
        hand_before = len(engine._zone(survivor.hand_zone_id).card_ids)
        self.drive(engine, engine._player_dies(dead.player_id, None),
                   lambda request: "draw" if request.kind == "peasant_aid" else "pass")
        self.assertEqual(len(engine._zone(survivor.hand_zone_id).card_ids), hand_before + 2)

        engine = self.two_engine(landlord="AI1")
        self.drive(engine, engine._player_dies(engine._player("AI2").player_id, None))
        self.assertIsNone(engine.state.result)             # one peasant gone, the other alive: nothing yet

    def test_the_sides_and_the_ends_have_their_words(self) -> None:
        engine = self.two_engine()
        engine._kill_player("AI1", None)
        self.assertIsNone(engine.state.result)
        engine._kill_player("AI2", None)
        self.assertEqual((engine.state.result, engine.player_outcome), ("landlord_side_win", "win"))
        engine = self.two_engine()
        engine._kill_player("P1", None)
        self.assertEqual((engine.state.result, engine.player_outcome), ("peasant_side_win", "loss"))
