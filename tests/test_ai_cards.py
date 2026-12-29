"""What a card is worth to the computer (``engine/ai_cards.py``): by its kind, by whom it names, by what lies on the
table and by what is believed of the seats that are hidden.

The values here are what a probe printed in these scenes (the probe is kept in the round's folder, not in the suite).
What is pinned is that each rule moves the value the way it says and by how much, and what each difficulty does with
it -- never that the numbers are the best there are: whether the computer plays better is the arena's to say
(``tools/ai_arena.py``)."""
from __future__ import annotations

import unittest
from dataclasses import replace

from pokeshark.data.cards import CARD_BY_ID, CARD_KINDS
from pokeshark.data.modes import Difficulty, Identity
from pokeshark.engine.actions import ActionIntent, ChoiceOption, DecisionRequest, GameAction
from pokeshark.engine.ai import (
    SimpleAI,
    StrategicAI,
    _lookahead,
    _simple_action_score,
    _simple_option,
    make_personality_profile,
)
from pokeshark.engine.ai_beliefs import infer_public_identities, role_priors, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, NEVER, KEPT_WORTH, area_worth_most, card_score, _duel_win_chance, worth_taking
from pokeshark.engine.ai_view import call_may_be_answered
from pokeshark.engine.observation import PublicActionRecord
from pokeshark.engine.state import Visibility
from tests.test_stage2_rules import make_engine, put_equipment, put_hand, set_hero

LEVELS = (Difficulty.SIMPLE, Difficulty.MEDIUM, Difficulty.HARD)
PLAYED_IN_A_PHASE = ("sha", "tao", "lightning", "indulgence", "duel", "dismantle", "steal", "draw_two",
                     "borrow_sword", "barbarians", "arrows", "peach_garden", "harvest")
WORN = tuple(kind.kind_id for kind in CARD_KINDS if kind.category.value == "equipment")


# ---- scenes and actions, as the engine would build them ---------------------------------------------------------


def card_of(kind_id: str, suit: str | None = None) -> str:
    """A physical card of a kind (the first one in the deck, or of that suit)."""
    return next(f"card:{definition.definition_id}" for definition in CARD_BY_ID.values()
                if definition.kind_id == kind_id and (suit is None or definition.suit.value == suit))


def play(kind_id: str, card_id: str | None = None, *targets: str, by: str = "P1") -> GameAction:
    card_id = card_id or card_of(kind_id)
    head = "kill" if kind_id == "sha" else kind_id
    action_id = ":".join(["play", head, card_id.removeprefix("card:"), *targets])
    return GameAction(action_id, kind_id, ActionIntent(by, card_id=card_id, target_ids=targets))


def equip(kind_id: str, card_id: str | None = None, by: str = "P1") -> GameAction:
    card_id = card_id or card_of(kind_id)
    return GameAction(f"equip:{kind_id}:{card_id.removeprefix('card:')}", kind_id,
                      ActionIntent(by, card_id=card_id))


def skill(skill_id: str, *targets: str, card_id: str | None = None, choice: str | None = None) -> GameAction:
    head = "kill" if skill_id == "wusheng" else skill_id
    action_id = ":".join(["skill", head, *([card_id.removeprefix("card:")] if card_id else []), *targets])
    if skill_id == "zhiheng" and not targets and not card_id:
        action_id = "skill:zhiheng:choose"
    return GameAction(action_id, skill_id, ActionIntent("P1", card_id=card_id, skill_id=skill_id,
                                                        choice=choice, target_ids=targets))


def scene(mode: str = "duel", hero: str = "caocao", **flags) -> object:
    """An engine in the play phase of ``P1`` (``hero``), with nothing in the hand of ``P1``."""
    engine = make_engine(mode, hero, **flags)
    for card_id in tuple(engine._zone("P1.hand").card_ids):
        engine._move(card_id, "draw_pile", owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
    return engine


def five(hero: str = "caocao", roles: tuple[str, ...] = ("lord", "loyalist", "rebel", "rebel", "turncoat"),
         public: bool = False):
    """The five-player game, the seats given these identities in this order (P1, AI1, AI2, AI3, AI4); the lord's is
    public, the others' only where ``public`` is so."""
    engine = scene("five_player_identity", hero, identity=Identity.LORD)
    for player, role in zip(engine.state.players, roles):
        player.identity = role
        player.identity_public = public or role == "lord"
    return engine


def opened(game):
    """The game at the turn that opens it: no hidden seat has had a turn of its own yet, so none has let one pass
    (``ai_beliefs._by_quiet`` reads that, and a scene built at the third turn with no public record says two seats
    were quiet; ``tests/test_ai_roles.py`` has the scenes where seats have had their turns).  Takes what ``five``
    gives, or what ``seated`` does (the engine and the ids of its cards)."""
    (game[0] if isinstance(game, tuple) else game).state.turn_number = 1
    return game


def set_players(view, **by_id):
    """The view with some of its seats changed: ``set_players(view, AI1={"hp": 2})``."""
    return replace(view, players=tuple(replace(player, **by_id[player.player_id]) if player.player_id in by_id
                                       else player for player in view.players))


def policies(hero: str = "caocao", seed: int = 3) -> dict[Difficulty, StrategicAI]:
    return {level: StrategicAI(difficulty=level, personality=make_personality_profile(hero, seed)) for level in LEVELS}


def all_policies(hero: str = "caocao", seed: int = 3) -> dict[str, object]:
    """The computer of every way it is made: the policy of the simple computer on its own (``baseline``, kept for the
    fixtures of the rules), and the strategic one at each difficulty -- which is what a game gives its seats."""
    return {"baseline": SimpleAI(), **{level.value: policy for level, policy in policies(hero, seed).items()}}


def chosen(policy, view, actions):
    """What the policy took (the id of the action, None where it took none), what it ranked and why."""
    taken = policy.choose_action(view, actions)
    trace = policy.decisions[-1]
    return taken.action_id if taken else None, trace.ranked_actions, trace.reason


def believes(view) -> dict:
    return infer_public_identities(view)


class CardsCase(unittest.TestCase):
    """The scenes every class here builds on."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.duel = scene()
        cls.duel_view = cls.duel.observation_for("P1")
        cls.two = scene("two_heroes")
        cls.two_view = cls.two.observation_for("P1")
        cls.table = opened(five())                 # the turn that opens the game: no hidden seat has had a turn yet
        cls.table_view = cls.table.observation_for("P1")
        cls.open = opened(five(public=True))
        cls.open_view = cls.open.observation_for("P1")


class EveryCardTests(CardsCase):
    def test_every_card_that_can_be_played_has_a_value_and_nothing_else_has(self):
        view = self.duel_view
        values = {kind: card_score(view, play(kind, *(("AI1",) if kind in {"sha", "duel", "dismantle", "steal", "indulgence"} else ())))
                  for kind in PLAYED_IN_A_PHASE}
        values["borrow_sword"] = card_score(view, play("borrow_sword", None, "AI1", "P1"))
        self.assertEqual(set(values), set(PLAYED_IN_A_PHASE))
        self.assertTrue(all(isinstance(value, int) for value in values.values()), values)
        worn = {kind: card_score(view, equip(kind)) for kind in WORN}
        self.assertEqual(len(worn), 22)
        self.assertTrue(all(isinstance(value, int) and value > 0 for value in worn.values()), worn)
        # a 闪 and a 无懈可击 are never played in a play phase: nothing is asked of them there
        self.assertEqual((card_score(view, play("shan")), card_score(view, play("negate"))), (0, 0))
        # a skill's doing is not a card's value, nor a card that a skill lends another kind
        self.assertIsNone(card_score(view, skill("zhiheng", choice="choose")))
        self.assertIsNone(card_score(view, skill("rende", "AI1", choice="choose")))
        self.assertIsNone(card_score(view, skill("wusheng", "AI1", card_id=card_of("tao"))))
        lent = GameAction(f"play:duel:{card_of('sha').removeprefix('card:')}:AI1", "技师",
                          ActionIntent("P1", card_id=card_of("sha"), skill_id="jolteon.jishi", choice="duel", target_ids=("AI1",)))
        self.assertIsNone(card_score(view, lent))


class PeachTests(CardsCase):
    def test_a_peach_is_kept_unless_it_would_be_thrown_away_or_the_computer_is_down_to_one(self):
        view = self.duel_view
        peach = card_of("tao")
        hand = lambda *cards: {"own_hand_card_ids": cards, "hand_count": len(cards)}
        full = set_players(view, P1={"hp": 4, "max_hp": 4})
        self.assertEqual(card_score(full, play("tao")), DECLINED)                     # nothing to heal
        kept = set_players(view, P1={"hp": 3, "max_hp": 4, "hand_count": 2})
        self.assertEqual(card_score(kept, play("tao")), DECLINED)                     # kept for the moment someone is dying
        self.assertEqual(card_score(set_players(view, P1={"hp": 3, "max_hp": 4, "hand_count": 3}), play("tao")), DECLINED)
        over = set_players(view, P1={"hp": 3, "max_hp": 4, "hand_count": 4})
        self.assertEqual(card_score(over, play("tao")), 105)                          # one card too many: it heals now
        low = set_players(view, P1={"hp": 1, "max_hp": 4, "hand_count": 1})
        self.assertEqual(card_score(low, play("tao")), 115)
        spare = set_players(view, P1={"hp": 3, "max_hp": 4, **hand(peach, peach, peach)})
        self.assertEqual(card_score(spare, play("tao")), 105)                         # one stays in the hand
        one = set_players(view, P1={"hp": 3, "max_hp": 4, **hand(peach, card_of("shan"))})
        self.assertEqual(card_score(one, play("tao")), DECLINED)
        pair = set_players(view, P1={"hp": 3, "max_hp": 4, **hand(peach, peach, card_of("shan"))})
        self.assertEqual(card_score(pair, play("tao")), 105)                         # two: one stays
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(chosen(policy, kept, (play("tao"),))[0], None)
                self.assertEqual(chosen(policy, over, (play("tao"),))[0], play("tao").action_id)

    def test_drawing_two_comes_before_the_rest(self):
        self.assertEqual(card_score(self.duel_view, play("draw_two")), 85)


class KillTests(CardsCase):
    def test_a_kill_is_worth_more_at_a_seat_that_is_near_dying_and_has_little_to_answer_with(self):
        red = play("sha", card_of("sha", "hearts"), "AI1")
        worth = lambda **seat: card_score(set_players(self.duel_view, AI1={"hp": 4, "max_hp": 4, "hand_count": 4, **seat}), red)
        self.assertEqual(worth(), 60)
        self.assertEqual(worth(hp=3, hand_count=2), 71)      # one vigour gone, two cards in the hand
        self.assertEqual(worth(hp=1, hand_count=0), 107)     # three gone and nothing in the hand
        self.assertEqual(worth(hp=1, hand_count=3), 92)
        self.assertEqual(worth(hp=2, hand_count=1), 82)

    def test_a_black_kill_is_never_spent_at_a_renwang_shield(self):
        black = play("sha", card_of("sha", "spades"), "AI1")
        red = play("sha", card_of("sha", "hearts"), "AI1")
        shield = set_players(self.duel_view, AI1={"equipment_card_ids": (card_of("renwang_shield"),)})
        self.assertEqual(card_score(shield, black), NEVER)
        self.assertEqual(card_score(shield, red), 60)
        with_sword = set_players(shield, P1={"equipment_card_ids": (card_of("qinggang_sword"),)})
        self.assertEqual((card_score(with_sword, black), card_score(with_sword, red)), (60, 60))
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(chosen(policy, shield, (black,))[0], None)

    def test_a_bagua_formation_makes_a_kill_worth_less(self):
        red = play("sha", card_of("sha", "hearts"), "AI1")
        armour = set_players(self.duel_view, AI1={"equipment_card_ids": (card_of("bagua_formation"),)})
        self.assertEqual(card_score(armour, red), 40)
        self.assertEqual(card_score(set_players(armour, P1={"equipment_card_ids": (card_of("qinggang_sword"),)}), red), 60)

    def test_the_sword_that_ignores_the_armour_goes_on_before_the_kill_it_lets_through(self):
        engine, _ = scene(), None
        put_equipment(engine, "AI1", "renwang_shield")
        black = put_hand(engine, "P1", "sha", suit="spades")
        sword = put_hand(engine, "P1", "qinggang_sword")
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                taken = policy.choose_action(engine.observation_for("P1"), engine.available_actions("P1"))
                self.assertEqual(taken.intent.card_id, sword)

    def test_an_armour_goes_before_the_kill_at_it(self):
        view = set_players(self.duel_view, AI1={"equipment_card_ids": (card_of("bagua_formation"),)})
        red = play("sha", card_of("sha", "hearts"), "AI1")
        plain = self.duel_view
        for kind, base in (("dismantle", 50), ("steal", 60)):
            with self.subTest(kind=kind):
                trick = play(kind, None, "AI1")
                self.assertEqual(card_score(plain, trick, believes(plain)), base)
                self.assertEqual(card_score(view, trick, believes(view)), base + 8)                 # the armour on the seat
                self.assertEqual(card_score(view, trick, believes(view), (trick, red)), base + 8 + 12)   # and a 杀 held for it


class DuelTests(CardsCase):
    def test_how_likely_a_duel_is_won(self):
        self.assertEqual((_duel_win_chance(0, 0), _duel_win_chance(3, 0), _duel_win_chance(1, 1)), (1.0, 1.0, 1.0))
        self.assertAlmostEqual(_duel_win_chance(0, 1), 1 - 44 / 160)
        self.assertEqual([round(_duel_win_chance(kills, 5), 4) for kills in range(4)], [0.2003, 0.5802, 0.8684, 0.9777])
        self.assertEqual([round(_duel_win_chance(1, hand), 4) for hand in (2, 3, 4)], [0.9244, 0.8147, 0.6955])

    def test_the_middle_and_the_hard_computer_weigh_the_kills_they_hold(self):
        duel = play("duel", None, "AI1")
        hand = lambda *cards: {"own_hand_card_ids": cards, "hand_count": len(cards)}
        view = set_players(self.duel_view, P1={"hp": 4, "max_hp": 4, **hand()}, AI1={"hp": 4, "max_hp": 4})
        kills = (card_of("sha"), card_of("sha", "diamonds"), card_of("sha", "clubs"), card_of("sha", "hearts"))
        self.assertEqual([card_score(set_players(view, P1={"hp": 4, "max_hp": 4, **hand(*kills[:n])}), duel, believes(view))
                          for n in range(4)], [10, 58, 86, 93])
        self.assertEqual([card_score(set_players(view, AI1={"hp": 4, "max_hp": 4, "hand_count": n}), duel, believes(view))
                          for n in (0, 1, 2, 5)], [109, 72, 44, 2])
        # a 闪 with 龙胆 and a red card with 武圣 stand for a 杀
        for hero, lender in (("zhaoyun", card_of("shan")), ("guanyu", card_of("tao")), ("guanyu", card_of("sha", "hearts"))):
            with self.subTest(hero=hero, lender=lender.removeprefix("card:")[:9]):
                lent = set_players(scene("duel", hero).observation_for("P1"), P1={"hp": 4, "max_hp": 4, **hand()},
                                   AI1={"hp": 4, "max_hp": 4, "hand_count": 4})
                self.assertEqual(card_score(lent, duel, believes(lent)), 10)
                self.assertEqual(card_score(set_players(lent, P1={"hp": 4, **hand(card_of("dismantle", "spades"))}), duel, believes(lent)), 10)   # a black card lends nothing
                self.assertEqual(card_score(set_players(lent, P1={"hp": 4, **hand(lender)}), duel, believes(lent)), 58)

    def test_at_one_vigour_a_duel_is_picked_up_only_with_the_odds_on_its_side(self):
        duel = play("duel", None, "AI1")
        hand = lambda *cards: {"own_hand_card_ids": cards, "hand_count": len(cards)}
        view = set_players(self.duel_view, P1={"hp": 1, "max_hp": 4, **hand()}, AI1={"hp": 4, "max_hp": 4})
        kills = (card_of("sha"), card_of("sha", "diamonds"))
        self.assertEqual([card_score(set_players(view, P1={"hp": 1, "max_hp": 4, **hand(*kills[:n])}), duel, believes(view))
                          for n in range(3)], [DECLINED, DECLINED, 86])
        few = set_players(view, AI1={"hp": 4, "max_hp": 4, "hand_count": 1})
        self.assertEqual([card_score(set_players(few, P1={"hp": 1, "max_hp": 4, **hand(*kills[:n])}), duel, believes(few))
                          for n in range(2)], [DECLINED, 104])
        # the simple computer duels whatever it holds
        self.assertEqual([card_score(set_players(view, P1={"hp": 1, "max_hp": 4, **hand(*kills[:n])}), duel) for n in range(3)],
                         [DECLINED, DECLINED, 46])

    def test_wushuang_costs_the_computer_two_kills_a_round(self):
        duel = play("duel", None, "AI1")
        hand = lambda *cards: {"own_hand_card_ids": cards, "hand_count": len(cards)}
        view = set_players(self.duel_view, P1={"hp": 4, "max_hp": 4, **hand(card_of("sha"))},
                           AI1={"hp": 4, "max_hp": 4, "hand_count": 4, "skills": ("wushuang",)})
        self.assertEqual(card_score(view, duel, believes(view)), 58 - 15)
        without = set_players(view, AI1={"hp": 4, "max_hp": 4, "hand_count": 4, "skills": ()})
        self.assertEqual(card_score(without, duel, believes(without)), 58)


class TrickTests(CardsCase):
    def test_what_there_is_to_break_or_to_take(self):
        plain = set_players(self.duel_view, AI1={"hp": 4, "max_hp": 4, "hand_count": 2})
        armour = set_players(plain, AI1={"hp": 4, "max_hp": 4, "hand_count": 2, "equipment_card_ids": (card_of("bagua_formation"),)})
        weapon = set_players(plain, AI1={"hp": 4, "max_hp": 4, "hand_count": 2, "equipment_card_ids": (card_of("crossbow"),)})
        for view, steal, dismantle, indulgence in ((plain, 61, 51, 62), (armour, 69, 59, 65), (weapon, 65, 55, 65)):
            with self.subTest(worn=view.players[1].equipment_card_ids):
                self.assertEqual((card_score(view, play("steal", None, "AI1")), card_score(view, play("dismantle", None, "AI1")),
                                  card_score(view, play("indulgence", None, "AI1"))), (steal, dismantle, indulgence))
        # a seat with many cards is worth an indulgence: its turn is the more worth taking away
        # a seat with four cards is worth stopping more than one with little in its hand
        many = set_players(plain, AI1={"hp": 4, "max_hp": 4, "hand_count": 4})
        self.assertEqual(card_score(many, play("indulgence", None, "AI1")), 59)

    def test_nothing_hurts_a_seat_on_ones_own_side_but_a_delayed_trick_comes_off_it(self):
        view = self.open_view
        self.assertEqual([(player.player_id, player.identity) for player in view.players],
                         [("P1", "lord"), ("AI1", "loyalist"), ("AI2", "rebel"), ("AI3", "rebel"), ("AI4", "turncoat")])
        kinds = ("sha", "duel", "dismantle", "steal", "indulgence")
        at_ally = [play(kind, None, "AI1") for kind in kinds]
        at_enemy = [play(kind, None, "AI2") for kind in kinds]
        self.assertEqual([card_score(view, action) for action in at_ally], [DECLINED] * len(kinds))
        self.assertEqual([card_score(view, action, believes(view)) for action in at_ally], [DECLINED] * len(kinds))
        # 借刀杀人 names two seats: the loyalist holds no weapon here, so the rebel AI2 is asked to hit the loyalist
        self.assertEqual(card_score(view, play("borrow_sword", None, "AI2", "AI1")), DECLINED)
        # by the public identities alone (the rebel is 吕布, whose 无双 makes a duel his); the lord's side goes for the
        # rebels first since #31: 12 more on the 杀, the duel and the 乐不思蜀
        self.assertEqual([card_score(view, action) for action in at_enemy], [72, 58, 50, 60, 71])
        # weighed by what the computer holds against a duel it is likely to lose: four cards against none
        self.assertEqual(card_score(view, at_enemy[1], believes(view)), DECLINED)
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                kill = play("sha", card_of("sha", "hearts"), "AI1")
                self.assertIsNone(policy.choose_action(view, (kill,)))
                self.assertEqual(policy.choose_action(view, (kill, play("sha", card_of("sha", "spades"), "AI2"))).intent.target_ids, ("AI2",))
        under = set_players(view, AI1={"judgment_card_ids": (card_of("indulgence"),)})
        self.assertEqual((card_score(under, play("dismantle", None, "AI1")), card_score(under, play("steal", None, "AI1"))), (40, 40))

    def test_rebels_aim_at_the_lord(self):
        # the rebel AI2 looks: the lord and the loyalist are given the same vigour and hand, so that only the side differs
        seats = {"hp": 4, "max_hp": 4, "hand_count": 2}
        view = set_players(self.open.observation_for("AI2"), P1=seats, AI1=seats)
        as_rebel = lambda kind, target: card_score(view, play(kind, None, target, by="AI2"), believes(view))
        self.assertEqual((as_rebel("sha", "P1"), as_rebel("sha", "AI1")), (99, 77))       # +25 on the lord, who is 曹操: his 奸雄 takes 3 off;
        self.assertEqual((as_rebel("dismantle", "P1"), as_rebel("dismantle", "AI1")), (63, 51))
        loyalist = self.open.observation_for("AI1")
        self.assertEqual([card_score(loyalist, play(kind, None, "P1", by="AI1")) for kind in ("sha", "dismantle", "indulgence")],
                         [DECLINED] * 3)


class BeliefTests(CardsCase):
    def test_what_may_be_said_before_anything_was_done(self):
        view = self.table_view
        self.assertEqual([(player.player_id, player.identity) for player in view.players],
                         [("P1", "lord"), ("AI1", None), ("AI2", None), ("AI3", None), ("AI4", None)])
        priors = role_priors(view)
        self.assertEqual(priors["P1"], {"lord": 1.0})
        for name in ("AI1", "AI2", "AI3", "AI4"):
            self.assertEqual(priors[name], {"loyalist": 0.25, "rebel": 0.5, "turncoat": 0.25})
        self.assertEqual(infer_public_identities(view), priors)
        third = {"loyalist": 1 / 3, "rebel": 1 / 3, "turncoat": 1 / 3}
        rebel = role_priors(self.table.observation_for("AI2"))
        self.assertEqual(rebel["P1"], {"lord": 1.0})
        self.assertEqual(rebel["AI2"], {"rebel": 1.0})
        self.assertEqual([rebel[name] for name in ("AI1", "AI3", "AI4")], [third] * 3)
        self.assertEqual(role_priors(self.duel_view), {"P1": {"opposing_side": 1.0}, "AI1": {}})
        self.assertEqual(role_priors(self.two_view)["AI1"], {"peasant": 1.0})

    def test_no_computer_hurts_a_quiet_seat_and_every_one_reads_who_struck_the_lord(self):
        full = lambda view: set_players(view, **{name: {"hp": 4, "max_hp": 4, "hand_count": 2} for name in ("AI1", "AI2", "AI3", "AI4")})
        lord = full(self.table_view)
        red = lambda target, by="P1": play("sha", card_of("sha", "hearts"), target, by=by)
        # by the roles left alone (the simple computer, either way it is made) and by everything that was done (the
        # others): the lord leaves every hidden seat alone until it did something -- until #31 each was worth 64 here,
        # his loyalist one time in four --, and so does a rebel (75 until #31)
        self.assertEqual([card_score(lord, red(name)) for name in ("AI1", "AI2", "AI3", "AI4")], [DECLINED] * 4)
        self.assertEqual([card_score(lord, red(name), believes(lord)) for name in ("AI1", "AI2", "AI3", "AI4")], [DECLINED] * 4)
        rebel = full(self.table.observation_for("AI2"))
        self.assertEqual([card_score(rebel, red(name, "AI2")) for name in ("AI1", "AI3", "AI4")], [DECLINED] * 3)
        self.assertEqual([card_score(rebel, red(name, "AI2"), believes(rebel)) for name in ("AI1", "AI3", "AI4")], [DECLINED] * 3)
        # a seat that struck the lord: read the same by the one kind the simple computer reads and by every kind
        harmed = replace(lord, public_actions=(PublicActionRecord(1, "AI3", "sha", ("P1",)),
                                               PublicActionRecord(2, "AI4", "wusheng", ("P1",))))
        after = infer_public_identities(harmed)
        self.assertEqual({role: round(value, 3) for role, value in after["AI3"].items()},
                         {"loyalist": 0.003, "rebel": 0.915, "turncoat": 0.082})
        self.assertEqual((simple_beliefs(harmed)["AI3"], simple_beliefs(harmed)["AI4"]), (after["AI3"], after["AI4"]))
        self.assertEqual(after["AI1"], role_priors(lord)["AI1"])
        self.assertEqual((card_score(harmed, red("AI3")), card_score(harmed, red("AI3"), after)), (76, 76))   # 65 and 11: the rebels go first
        # a rebel: a seat that struck the lord is on its own side, and every computer leaves it alone (the rebel is 吕布
        # in this scene: his 无双 asks two 闪 for his 杀, which is worth 12 more to him -- since #29)
        fought = replace(rebel, public_actions=(PublicActionRecord(1, "AI1", "sha", ("P1",)),))
        self.assertEqual({role: round(value, 3) for role, value in infer_public_identities(fought)["AI1"].items()},
                         {"loyalist": 0.006, "rebel": 0.843, "turncoat": 0.151})
        self.assertEqual(simple_beliefs(fought)["AI1"], infer_public_identities(fought)["AI1"])
        self.assertEqual((card_score(fought, red("AI1", "AI2")), card_score(fought, red("AI1", "AI2"), believes(fought))),
                         (DECLINED, DECLINED))
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertIsNone(chosen(policy, fought, (red("AI1", "AI2"),))[0])
        # the boundary, by a belief made by hand: the lord (since 2026-12-29) hurts a seat believed a rebel
        # ``REBEL_SUSPECT`` surely and no other (until #31 a seat believed on his side more than ``SURELY_AGAINST`` was
        # not hurt, let it be the more surely against him; until 2026-12-29 seven in ten a rebel was left alone too)
        edge = set_players(self.table_view, AI1={"hp": 1, "hand_count": 0})
        at_edge = play("sha", card_of("sha", "hearts"), "AI1")
        self.assertEqual([card_score(edge, at_edge, {"AI1": {"loyalist": loyal, "rebel": 1 - loyal, "turncoat": 0.0}}) for loyal in (0.5, 0.26, 0.25, 0.0)],
                         [DECLINED, DECLINED, 95, 137])          # three quarters a rebel: 69, for the quarter of a loyalist

    def test_the_others_read_also_what_a_seat_did_to_one_that_struck_the_lord(self):
        lord = set_players(self.table_view, **{name: {"hp": 4, "max_hp": 4, "hand_count": 2} for name in ("AI1", "AI2", "AI3", "AI4")})
        helped = replace(lord, public_actions=(PublicActionRecord(1, "AI3", "sha", ("P1",)),
                                               PublicActionRecord(2, "AI1", "qingnang", ("AI3",))))
        after = infer_public_identities(helped)
        self.assertEqual({role: round(value, 3) for role, value in after["AI1"].items()},
                         {"loyalist": 0.028, "rebel": 0.761, "turncoat": 0.21})      # 青囊 for a seat that struck the lord
        self.assertEqual(simple_beliefs(helped)["AI1"], role_priors(lord)["AI1"])       # the simple computer reads nothing of it
        at_helper = play("sha", card_of("sha", "hearts"), "AI1")
        self.assertEqual((card_score(helped, at_helper), card_score(helped, at_helper, after)), (DECLINED, 72))
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(chosen(policy, helped, (at_helper,))[0] is not None, name in {"medium", "hard"})


class TableTests(CardsCase):
    """Cards that take every seat the same way.  In the game of two heroes (斗地主) ``P1`` is the scene's landlord,
    alone against ``AI1`` and ``AI2``, the two peasants, who are on one side."""

    def hands(self, view, **by_id):
        return set_players(view, **{name: {"hand_count": count} for name, count in by_id.items()})

    def test_arrows_and_barbarians_are_worth_what_they_do_to_each_side(self):
        view = self.hands(self.two_view, AI1=4, AI2=4)
        self.assertEqual([(player.player_id, player.identity) for player in view.players],
                         [("P1", "landlord"), ("AI1", "peasant"), ("AI2", "peasant")])
        both = lambda cards: self.hands(view, AI1=cards, AI2=cards)
        # (a 闪 is 24 of the 160 cards since the 军争 deck: these were [28, 50, 71] while the share was written 23)
        self.assertEqual([card_score(both(cards), play("arrows")) for cards in (4, 2, 1)], [27, 49, 71])
        # fewer seats hold a 杀 than a 闪: 南蛮入侵 lands the more surely
        self.assertEqual([card_score(both(cards), play("barbarians")) for cards in (4, 2, 1)], [14, 36, 60])
        # a seat near dying with nothing in its hand is worth the most to hit
        dying = set_players(both(1), AI1={"hp": 1}, AI2={"hp": 1})
        self.assertEqual(card_score(dying, play("arrows")), 90)
        # from the other side one of the two taken is on the computer's own side: not worth a card
        other = self.hands(self.two.observation_for("AI1"), P1=4, AI2=4)
        arrows = GameAction(play("arrows").action_id, "arrows", ActionIntent("AI1", card_id=card_of("arrows")))
        self.assertEqual(card_score(other, arrows), DECLINED)

    def test_a_harvest_is_for_the_side_that_draws_more_of_it(self):
        alone = self.hands(self.two_view, AI1=4, AI2=4)
        self.assertEqual(card_score(alone, play("harvest")), DECLINED)          # both enemies draw
        pair = self.hands(self.two.observation_for("AI1"), P1=4, AI2=4)
        harvest = GameAction(play("harvest").action_id, "harvest", ActionIntent("AI1", card_id=card_of("harvest")))
        self.assertEqual(card_score(pair, harvest, believes(pair)), 26)

    def test_a_peach_garden_heals_ones_own_side_more_than_the_other(self):
        view = self.hands(self.two_view, AI1=4, AI2=4)
        at = lambda me, *them: set_players(set_players(view, P1={"hp": me}),
                                           **{name: {"hp": hp} for name, hp in them})
        self.assertEqual(card_score(at(3), play("peach_garden")), 20)                            # one of four gone, the enemies whole
        self.assertEqual(card_score(at(3, ("AI1", 2), ("AI2", 1)), play("peach_garden")), DECLINED)   # the two wounded enemies outweigh the one self-heal
        self.assertEqual(card_score(at(2, ("AI1", 2), ("AI2", 1)), play("peach_garden")), 8)     # two self-heals (40) less the enemies' two units (32)
        self.assertEqual(card_score(at(4), play("peach_garden")), DECLINED)
        self.assertEqual(card_score(at(4, ("AI1", 1), ("AI2", 1)), play("peach_garden")), DECLINED)
        open = self.open_view
        wounded = set_players(open, P1={"hp": 3}, AI2={"hp": 1})
        self.assertEqual((card_score(wounded, play("peach_garden")), card_score(wounded, play("peach_garden"), believes(wounded))),
                         (24, 24))
        both = set_players(wounded, AI1={"hp": 1})
        self.assertEqual(card_score(both, play("peach_garden"), believes(both)), 40)

    def test_in_five_players_each_side_is_weighed(self):
        two_cards = {name: {"hand_count": 2} for name in ("AI1", "AI2", "AI3", "AI4")}
        view = set_players(self.open_view, **two_cards)
        arrows = lambda by="P1": card_score(set_players(self.open.observation_for(by), **two_cards),
                                           play("arrows", by=by), believes(view))
        # the lord: the loyalist taken against two rebels and a turncoat, the loyalist's wound counted half as much
        # again where he can hardly answer (since 2026-12-29: 49 until then); the rebel: the turncoat and the lord's
        # side against one rebel, the fellow rebel's wound counted half as much again (74 until 2026-12-29); the
        # turncoat: the lord is its own while a rebel lives (his fall is its loss), and with every seat as able to
        # answer as the lord there is nothing in it for the turncoat (73 until 2026-12-29)
        self.assertEqual((arrows(), arrows("AI2"), arrows("AI4")), (37, 62, DECLINED))      # the 闪 are 24 of 160 (above)
        self.assertEqual(card_score(view, play("barbarians"), believes(view)), 27)
        self.assertEqual(card_score(view, play("harvest"), believes(view)), DECLINED)         # as many enemies draw as allies
        self.assertEqual(card_score(set_players(self.open.observation_for("AI2"), **two_cards),
                                    GameAction(play("harvest").action_id, "harvest", ActionIntent("AI2", card_id=card_of("harvest"))),
                                    believes(view)), DECLINED)
        # by the roles left alone the rebel sees the lord whole against it and each other seat a third on its side:
        # the same as with every identity public; a lord with nothing in his hand is worth more to hit
        hidden = set_players(self.table.observation_for("AI2"), **two_cards, P1={"hand_count": 2})
        self.assertEqual(card_score(hidden, play("arrows", by="AI2")), 49)             # as above: 24 闪 of 160
        self.assertEqual(card_score(set_players(hidden, P1={"hand_count": 0}), play("arrows", by="AI2")), 74)
        # a seat that has fallen is not taken
        fallen = set_players(view, AI3={"alive": False})
        self.assertEqual(card_score(fallen, play("arrows"), believes(view)), 12)             # as above: 24 闪 of 160


class BorrowSwordTests(CardsCase):
    def armed(self):
        return set_players(self.open_view, AI1={"equipment_card_ids": (card_of("qinggang_sword"),)},
                           AI2={"equipment_card_ids": (card_of("crossbow"),)})

    def test_the_wielder_is_not_on_ones_side_nor_the_victim(self):
        view = self.armed()
        at = lambda wielder, victim: card_score(view, play("borrow_sword", None, wielder, victim), believes(view))
        self.assertEqual([at("AI2", "AI3"), at("AI3", "AI2"), at("AI1", "AI2"), at("AI2", "AI1"), at("AI1", "AI3")],
                         [56, 50, DECLINED, DECLINED, DECLINED])
        # one rebel is made to hit another, known to be on its side: the better for it by 8 (56 against 50, the
        # wielder's weapon aside); the turncoat is no victim while a rebel lives (since 2026-12-29 the lord's side
        # goes for the rebels first: 42 until that day)
        self.assertEqual((at("AI2", "AI3"), at("AI3", "AI2"), at("AI3", "AI4")), (56, 50, DECLINED))
        # hidden identities: a seat that has shown nothing against the lord is neither made to strike nor struck, by
        # the roles left alone or by everything that was done (until #31 it was believed a rebel by one in two, and the
        # value was 42); where both struck the lord, the one is made to hit the other as surely as where both are known
        hidden = lambda *done: replace(self.table_view, public_actions=tuple(
            PublicActionRecord(index, actor, kind, targets) for index, (actor, kind, targets) in enumerate(done, 1)))
        quiet = hidden(("AI3", "sha", ("P1",)))
        self.assertEqual((card_score(quiet, play("borrow_sword", None, "AI3", "AI1")),
                          card_score(quiet, play("borrow_sword", None, "AI3", "AI1"), believes(quiet))), (DECLINED, DECLINED))
        both = hidden(("AI3", "sha", ("P1",)), ("AI1", "sha", ("P1",)))
        at_hidden = lambda wielder, victim: (card_score(both, play("borrow_sword", None, wielder, victim)),
                                             card_score(both, play("borrow_sword", None, wielder, victim), believes(both)))
        self.assertEqual((at_hidden("AI3", "AI1"), at_hidden("AI1", "AI3")), ((42, 42), (42, 42)))

    def test_where_the_victim_is_the_computer_it_is_a_gamble_on_the_wielder_holding_no_kill(self):
        view = lambda cards, dodges=0: set_players(self.duel_view, AI1={"hand_count": cards},
                                                   P1={"hand_count": dodges, "own_hand_card_ids": (card_of("shan"),) * dodges})
        gamble = lambda cards, dodges=0: card_score(view(cards, dodges), play("borrow_sword", None, "AI1", "P1"))
        self.assertEqual([gamble(cards) for cards in (1, 2, 3, 5)], [16, 5, DECLINED, DECLINED])
        self.assertEqual([gamble(cards, 1) for cards in (1, 2, 3, 5)], [41, 30, 21, 10])

    def test_lightning_is_played_only_in_five_players_and_by_what_it_does_to_each_seat(self):
        """闪电 (since 2026-12-29, the user's rule: a card's effect is good or bad by whom it lands on): worth what three
        vigour are to the computer on each living seat, each by the share ``_lightning_shares`` gives it -- for the
        computer's own side against, for a seat against it for it -- and where a seat of three vigour or less may die
        of it, the more (``DEATH_BY_IT``).  Until that day the card was worth 24 to whoever had four vigour or more in
        a five-player game, whoever else it might fall on.  Here the rebel AI3 and the turncoat AI4 have three."""
        self.assertEqual(card_score(self.two_view, play("lightning")), DECLINED)
        self.assertEqual(card_score(self.open_view, play("lightning")), 10)                        # the lord, five vigour
        self.assertEqual(card_score(set_players(self.open_view, P1={"hp": 4}), play("lightning")), 10)
        loyalist = self.open.observation_for("AI1")
        lightning = GameAction(play("lightning").action_id, "lightning", ActionIntent("AI1", card_id=card_of("lightning")))
        self.assertEqual(card_score(loyalist, lightning), 27)
        # the loyalist at three vigour runs the 闪电's risk itself (114 of its worth against it): hardly worth it
        # where no enemy may die of it (4), the more where one may
        whole_enemies = {"AI3": {"hp": 4, "max_hp": 4}, "AI4": {"hp": 4, "max_hp": 4}}
        self.assertEqual(card_score(set_players(loyalist, AI1={"hp": 3}, **whole_enemies), lightning), 4)
        self.assertEqual(card_score(set_players(loyalist, AI1={"hp": 3}, AI3={"hp": 4, "max_hp": 4}), lightning), 10)


class EquipmentTests(CardsCase):
    def test_what_each_equipment_is_worth_on_an_empty_slot(self):
        view = self.duel_view
        self.assertEqual({kind: card_score(view, equip(kind)) for kind in WORN}, {
            "bagua_formation": 30, "renwang_shield": 26, "jueying": 24, "dilu": 24, "zhuahuangfeidian": 24,
            "chitu": 3, "dayuan": 3, "zixing": 3,
            "crossbow": 32, "qinggang_sword": 28, "double_swords": 22, "frost_sword": 24, "qinglong_blade": 24,
            "serpent_spear": 22, "axe": 24, "halberd": 22, "kirin_bow": 21,
            # the 军争 equipment (2026-12-23)
            "guzhu_dao": 22, "zhuque_fan": 19, "baiyin_lion": 26, "tengjia": 26, "hualiu": 20,
        })

    def test_what_the_table_makes_of_a_weapon_and_a_horse(self):
        kills = {"own_hand_card_ids": (card_of("sha"),) * 4, "hand_count": 4}
        self.assertEqual(card_score(set_players(self.duel_view, P1=kills), equip("crossbow")), 40)
        shield = set_players(self.duel_view, AI1={"equipment_card_ids": (card_of("renwang_shield"),)})
        self.assertEqual((card_score(shield, equip("qinggang_sword")), card_score(shield, equip("crossbow"))), (36, 32))
        open = self.open.observation_for("P1")
        self.assertEqual(open.distances_from_viewer, (("P1", 0), ("AI1", 1), ("AI2", 2), ("AI3", 2), ("AI4", 1)))
        # two seats against the lord's side are at distance two: a −1 horse brings them nearer, a longer reach reaches them
        self.assertEqual((card_score(open, equip("chitu"), believes(open)), card_score(open, equip("double_swords"), believes(open))),
                         (19, 28))
        self.assertEqual(card_score(self.table_view, equip("chitu")), 19)                         # the same by the roles left
        # a seat far off on the computer's own side is not one to go nearer to
        friend_far = set_players(open, AI2={"identity": "loyalist"})
        self.assertEqual((card_score(friend_far, equip("chitu"), believes(friend_far)),
                          card_score(friend_far, equip("double_swords"), believes(friend_far))), (11, 28))
        self.assertEqual(card_score(self.duel_view, equip("double_swords")), 22)

    def test_a_card_replaces_what_it_is_worth_more_than(self):
        wearing = lambda kind: set_players(self.duel_view, P1={"equipment_card_ids": (card_of(kind),)})
        replaced = {(old, new): card_score(wearing(old), equip(new)) for old, new in (
            ("renwang_shield", "bagua_formation"), ("bagua_formation", "renwang_shield"), ("renwang_shield", "renwang_shield"),
            ("bagua_formation", "bagua_formation"), ("qinggang_sword", "crossbow"), ("crossbow", "qinggang_sword"),
            ("jueying", "dilu"), ("kirin_bow", "crossbow"), ("crossbow", "kirin_bow"),
        )}
        self.assertEqual(replaced, {
            ("renwang_shield", "bagua_formation"): 7, ("bagua_formation", "renwang_shield"): -1,
            ("renwang_shield", "renwang_shield"): 3, ("bagua_formation", "bagua_formation"): 3,
            ("qinggang_sword", "crossbow"): 7, ("crossbow", "qinggang_sword"): -1, ("jueying", "dilu"): 3,
            ("kirin_bow", "crossbow"): 14, ("crossbow", "kirin_bow"): -8,
        })
        kills = {"own_hand_card_ids": (card_of("sha"),) * 3, "hand_count": 3}
        self.assertEqual(card_score(set_players(wearing("qinggang_sword"), P1=kills), equip("crossbow")), 13)


class CallTests(CardsCase):
    def test_the_lord_does_not_call_for_a_kill_no_hero_of_shu_could_give(self):
        liubei = five("liubei")
        heroes = [(player.player_id, player.hero_id) for player in liubei.observation_for("P1").players]
        self.assertEqual(heroes, [("P1", "liubei"), ("AI1", "zhangliao"), ("AI2", "lvbu"), ("AI3", "huangyueying"), ("AI4", "zhugeliang")])
        call = skill("jijiang", "AI2")
        view = liubei.observation_for("P1")
        # at a seat that has shown nothing against the lord the call is worth nothing (``is_against``, since #31)
        self.assertEqual((call_may_be_answered(view, "jijiang"), _simple_action_score(view, call)), (True, DECLINED))
        quiet = set_players(view, AI3={"hand_count": 0}, AI4={"hand_count": 0})
        self.assertEqual(_simple_action_score(quiet, call), NEVER)             # and where nobody could answer, never
        liubei._record_public_action(ActionIntent("AI2", card_id=card_of("sha"), target_ids=("P1",)))      # 吕布 struck the lord
        view = liubei.observation_for("P1")
        self.assertEqual((call_may_be_answered(view, "jijiang"), _simple_action_score(view, call)), (True, 74))    # 黄月英 and 诸葛亮
        # and the call's worth is weighed by the chance the blow it asks for lands (since #32)
        self.assertEqual(_lookahead(view, call, 74, believes(view)), (-35, "by_the_chance_the_blow_lands"))   # 24 闪 of 160
        for name in ("AI3", "AI4"):
            set_hero(liubei, name, "caocao")
        view = liubei.observation_for("P1")
        self.assertEqual((call_may_be_answered(view, "jijiang"), _simple_action_score(view, call)), (False, NEVER))
        self.assertIsNone(card_score(view, call))
        for name, policy in all_policies("liubei").items():
            with self.subTest(policy=name):
                self.assertEqual(chosen(policy, view, (call,))[0], None)
        set_hero(liubei, "AI3", "guanyu")
        view = liubei.observation_for("P1")
        self.assertEqual((call_may_be_answered(view, "jijiang"), _simple_action_score(view, call)), (True, 74))
        self.assertEqual(_simple_action_score(set_players(view, AI2={"hp": 3}), call), 75)
        empty = set_players(view, AI3={"hand_count": 0})
        self.assertEqual((call_may_be_answered(empty, "jijiang"), _simple_action_score(empty, call)), (False, NEVER))

    def test_the_lord_calls_for_a_flash_while_a_hero_of_wei_could_answer(self):
        caocao = five("caocao")
        shan = put_hand(caocao, "P1", "shan")
        request = DecisionRequest("flash", "P1", "", "", (
            ChoiceOption("pass", "放弃响应", "pass"), ChoiceOption(f"flash:{shan}", "打出【闪】", "flash", shan),
            ChoiceOption("hujia", "发动护驾", "hujia")), context=(("target_id", "P1"), ("source_id", "AI2")))
        heroes = [(player.player_id, player.hero_id, player.hand_count) for player in caocao.observation_for("P1").players]
        self.assertEqual(heroes, [("P1", "caocao", 1), ("AI1", "xuchu", 4), ("AI2", "lvbu", 4), ("AI3", "huangyueying", 4), ("AI4", "zhugeliang", 4)])
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(policy.choose_option(caocao.observation_for("P1"), request), "hujia")   # 许褚 is 魏, with cards
        self.assertEqual(_simple_option(caocao.observation_for("P1"), request), ("hujia", "call_hujia_first"))
        none = set_players(caocao.observation_for("P1"), AI1={"hand_count": 0})
        self.assertEqual(_simple_option(none, request), (f"flash:{shan}", "prefer_flash"))
        without = DecisionRequest("flash", "P1", "", "", (
            ChoiceOption("pass", "放弃响应", "pass"), ChoiceOption(f"flash:{shan}", "打出【闪】", "flash", shan),
            ChoiceOption("bagua", "发动八卦阵判定", "bagua")), context=(("target_id", "P1"), ("source_id", "AI2")))
        self.assertEqual(_simple_option(caocao.observation_for("P1"), without), ("bagua", "prefer_bagua"))

    def test_the_lord_calls_for_a_kill_in_a_duel_first(self):
        liubei = five("liubei")
        kill = card_of("sha")
        request = DecisionRequest("duel_kill", "P1", "", "", (
            ChoiceOption("pass", "放弃响应", "pass"), ChoiceOption(f"kill:{kill}", "打出【杀】", "kill", kill),
            ChoiceOption("jijiang", "发动激将", "jijiang")), context=(("target_id", "AI2"),))
        view = liubei.observation_for("P1")
        for name, policy in all_policies("liubei").items():
            with self.subTest(policy=name):
                self.assertEqual(policy.choose_option(view, request), "jijiang")                 # two heroes of 蜀 with cards
        self.assertEqual(_simple_option(view, request), ("jijiang", "call_jijiang_first"))
        none = set_players(view, AI3={"hand_count": 0}, AI4={"hand_count": 0})
        self.assertEqual(_simple_option(none, request), (f"kill:{kill}", "prefer_kill"))


class PipelineTests(CardsCase):
    def test_a_card_is_played_for_its_value_and_a_skill_by_what_it_does(self):
        view = self.duel_view
        draw = play("draw_two")
        rende = skill("rende", "AI1", choice="choose")
        for level, policy in policies().items():
            with self.subTest(level=level.value):
                hard = level is Difficulty.HARD
                self.assertEqual(chosen(policy, view, (draw, rende)), (
                    draw.action_id,
                    (("play:draw_two:" + card_of("draw_two").removeprefix("card:"), 105 if hard else 85),
                     ("skill:rende:AI1", -40 if hard else -10)),
                    "cards+draw_before_commit" if hard else "cards",       # the card by its value, the skill by what it does: 仁德 gives
                ))                                                           # nothing to a seat against it (the hard one's own term on top)
                self.assertEqual(chosen(policy, view, (rende,))[2], "no_positive_policy_score")
        self.assertEqual(SimpleAI().choose_action(view, (draw, rende)), draw)

    def test_what_a_skill_lends_is_worth_less_the_card_it_lends(self):
        # until 2026-12-16 these lines took the difference from the computer's own limit, not the seat's; and three lines
        # that compared a whole skill id with the short name the engine sends never ran (PENDING 1): they are gone, and
        # since #29 what a skill lends is worth what it lends less the card (engine/ai_skills.py)
        big = set_players(self.duel_view, AI1={"hp": 5, "max_hp": 5})
        self.assertEqual(_simple_action_score(big, skill("wusheng", "AI1", card_id=card_of("tao"))), 50)
        self.assertEqual(_simple_action_score(big, skill("qixi", "AI1", card_id=card_of("sha", "spades"))), 44)
        self.assertEqual(_simple_action_score(self.duel_view, skill("wusheng", "AI1", card_id=card_of("tao"))), 50)
        # a skill that is no action of the play phase (it is asked for, or it goes by itself) has no value of a skill
        for asked_for in ("yingzi", "biyue", "tieji"):
            self.assertEqual(_simple_action_score(self.duel_view, GameAction(f"skill:{asked_for}", asked_for,
                                                                            ActionIntent("P1", skill_id=asked_for))), 0)

    def test_what_is_taken_out_of_a_seat_and_out_of_a_harvest(self):
        view = self.open_view
        areas = lambda *names: {name: name for name in names}
        target = next(player for player in view.players if player.player_id == "AI2")
        self.assertEqual((area_worth_most(target, areas("hand", "equipment", "judgment"), 0.0),
                          area_worth_most(target, areas("hand", "equipment", "judgment"), 1.0)), ("equipment", "judgment"))
        self.assertEqual(area_worth_most(target, areas("hand"), 0.0), "hand")
        self.assertEqual(area_worth_most(target, areas("hand"), 1.0), None)
        self.assertEqual(area_worth_most(None, areas("hand"), 0.0), None)
        picks = lambda *kinds, kind="card": tuple(ChoiceOption(f"{kind}:{card_of(item)}", item, kind, card_of(item)) for item in kinds)
        # what lies open on a seat comes off by what it is worth to its holder: the armour before a weapon
        for kind in ("dismantle", "steal"):
            with self.subTest(kind=kind):
                request = DecisionRequest(f"{kind}_visible_card", "P1", "", "", picks("sha", "kirin_bow", "bagua_formation", "crossbow"),
                                          context=(("target_id", "AI2"),))
                self.assertEqual(_simple_option(view, request), (f"card:{card_of('bagua_formation')}", "the_card_worth_most"))
        # out of a 五谷丰登 the best card of those shown is taken
        request = DecisionRequest("harvest_pick", "P1", "", "", picks("sha", "bagua_formation", "tao", "kirin_bow", kind="take"))
        self.assertEqual(_simple_option(view, request), (f"take:{card_of('tao')}", "the_card_worth_most"))
        self.assertEqual([worth_taking(card_of(kind)) for kind in ("tao", "shan", "sha", "negate", "draw_two", "indulgence", "bagua_formation", "crossbow", "chitu", "lightning", "harvest")],
                         [10, 9, 6, 8, 8, 7, 9.5, 5.5, 4, 1, 3.5])
        self.assertEqual(set(KEPT_WORTH), {kind.kind_id for kind in CARD_KINDS})     # every kind of card has its worth

    def test_which_area_is_named(self):
        view = self.open_view
        options = tuple(ChoiceOption(name, name, name) for name in ("hand", "equipment", "judgment"))
        ask = lambda view, names=("hand", "equipment", "judgment"): _simple_option(
            view, DecisionRequest("steal_area", "P1", "", "", tuple(ChoiceOption(name, name, name) for name in names),
                                  context=(("target_id", "AI2"),)), believes(view))
        self.assertEqual(ask(view), ("equipment", "the_area_worth_most"))
        self.assertEqual(ask(view, ("hand",)), ("hand", "the_area_worth_most"))
        as_loyalist = self.open.observation_for("AI1")
        under = set_players(as_loyalist, AI1={"judgment_card_ids": (card_of("indulgence"),)})
        self.assertEqual(_simple_option(under, DecisionRequest("dismantle_area", "P1", "", "", options, context=(("target_id", "AI1"),)), believes(under)),
                         ("judgment", "the_area_worth_most"))
        simple = self.table_view
        self.assertEqual(_simple_option(simple, DecisionRequest("steal_area", "P1", "", "", options, context=(("target_id", "AI2"),))),
                         ("equipment", "the_area_worth_most"))
        # by what was done in public: every computer reads that the seat struck the lord -- the one kind the simple one
        # reads (since #31) -- and the rebel's holds it the more surely on its own side: only the judgement area is
        # named there by all four (until #31 the simple computer went on by the roles left and took what lies open)
        rebel = set_players(self.table.observation_for("AI2"), **{name: {"hand_count": 2} for name in ("AI1", "AI3", "AI4")})
        fought = replace(rebel, public_actions=(PublicActionRecord(1, "AI1", "sha", ("P1",)),))
        asked = DecisionRequest("dismantle_area", "AI2", "", "", options, context=(("target_id", "AI1"),))
        self.assertEqual([policy.choose_option(fought, asked) for policy in all_policies().values()], ["judgment"] * 4)


class TurnTests(CardsCase):
    """A whole play phase, driven as the engine drives it."""

    def turn(self, level, cards, *, hp=2, shield=False):
        engine = scene()
        if shield:
            put_equipment(engine, "AI1", "renwang_shield")
        engine._player("P1").hp = hp
        placed = [put_hand(engine, "P1", kind, **suit) for kind, suit in cards]
        policy = StrategicAI(difficulty=level, personality=make_personality_profile("caocao", 3))
        engine.ai_by_player = {"P1": policy}
        engine._drive(engine._run_ai_play(engine._player("P1")))
        kinds = [("equip" if trace.chosen_action_id.startswith("equip:") else trace.chosen_action_id.split(":")[1])
                 if trace.chosen_action_id else None for trace in policy.decisions]
        return kinds, placed, engine

    def test_the_greatest_value_goes_first_until_nothing_positive_is_left(self):
        cards = [("tao", {}), ("draw_two", {}), ("sha", {"suit": "hearts"}), ("shan", {})]
        for level in LEVELS:
            with self.subTest(level=level.value):
                kinds, _, engine = self.turn(level, cards)
                # the simple computer kills before it duels; the middle and the hard one weigh the chance the 杀 lands
                # against the hand that may answer it (``_lookahead``, since #32) and duel first -- the duel is won
                # by the cards the two hold, and does not land off
                # the deck's new shares (the 军争 160, 2026-12-23) rank the kill first at every level
                self.assertEqual(kinds[:3], ["tao", "draw_two", "kill"])
                self.assertEqual(kinds[-1], None)
                self.assertEqual(len(engine.ai_issues), 0)

    def test_what_would_be_spent_for_nothing_is_kept_and_the_sword_goes_on_first(self):
        # the enemy wears a 仁王盾: the black 杀 is worth nothing until the 青釭剑 is on.  The two cards drawn are a
        # 决斗 and another card: the simple and the middle computer play the duel before the sword is on; the hard
        # one puts the sword on first, to kill with it after -- until #32 its own duel terms kept it off the duel
        # altogether (and since #32 the middle computer duels at all only since it weighs the chance a blow lands)
        cards = [("sha", {"suit": "spades"}), ("qinggang_sword", {}), ("draw_two", {})]
        for level in LEVELS:
            with self.subTest(level=level.value):
                kinds, placed, engine = self.turn(level, cards, shield=True)
                # the deck's new shares (the 军争 160, 2026-12-23) put the duel below the line here
                # the deck's new shares (the 军争 160, 2026-12-23): the simple one kills before the sword is on
                self.assertEqual(kinds, ["draw_two", "kill", "equip", None] if level is Difficulty.SIMPLE
                                 else ["draw_two", "equip", "kill", None])
                self.assertEqual(len(engine.ai_issues), 0)


if __name__ == "__main__":
    unittest.main()
