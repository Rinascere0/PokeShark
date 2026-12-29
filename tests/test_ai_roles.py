"""The computer's play by role in the identity game: the user's four points of 2026-12-29.

1. A card's or a skill's effect is good or bad by whom it lands on: the good ones go to the seats on the computer's
   side (``ai_beliefs.may_help``), the bad ones to the seats against it (``is_against``), whatever asks -- a trick
   that names one seat, a sweep, a 闪电, a window of 无懈可击, a skill of the wild kingdom that asks for a seat.
2. The camps are told apart from what was done in public: a rebel strikes the lord, one that strikes a rebel is a
   loyalist or the turncoat, and one that lets its turn pass (按兵不动) is the likelier the turncoat.
3. With the camps made out: the lord's side goes for the rebels, the rebels for the lord or -- where he is made out
   and the lord's side the stronger -- for the loyalist, the turncoat for whichever side has the more strength; with
   nothing made out a loyalist may strike any seat but the lord, and the rebels go for the lord.
4. The strength of a side (场况) is a sum over its seats of vigour, hand and equipment (``ai_view.seat_strength``).

What each role may hurt and how a blow is weighed is ``tests/test_ai_identity.py`` (re-pinned that day); this module
holds what was new that day.  The values are what a probe printed in these scenes (``tmp/probe/roles_values*.py`` of
the round's folder); what is pinned is what each rule does and by how much, never that the numbers are the best
there are: whether the computer plays better is the arena's to say (``tools/ai_arena.py``).

The seats of the five-player scenes: the computer is the lord (P1), AI1 its loyalist, AI2 and AI3 rebels, AI4 the
turncoat; the lord's identity is public, the others' only where a scene says so."""
from __future__ import annotations

import unittest
from dataclasses import replace

from pokeshark.engine.actions import ActionIntent, GameAction
from pokeshark.engine.ai import _by_hint, _simple_option
from pokeshark.engine.ai_answers import answer as by_rule
from pokeshark.engine.ai_beliefs import (
    QUIET,
    _roles_left,
    is_against,
    shown_identities,
    may_help,
    role_priors,
    side_strength,
    simple_beliefs,
    turncoat_hunts,
    turns_taken,
)
from pokeshark.engine.ai_cards import (
    DECLINED,
    A_TURNCOAT_FIRST,
    FRIEND_AT_RISK,
    FRIEND_MAY_DIE,
    RUSH_AT,
    _goes_first,
    rushes_the_lord,
    THE_LOYALIST_FIRST,
    THE_LOYALIST_KNOWN,
    _sweep_kills_a_friend,
    card_score,
)
from pokeshark.engine.ai_view import seat_strength
from pokeshark.engine.ai_wild import answer as wild_answer, score as wild_score
from pokeshark.engine.observation import PublicActionRecord
from tests.test_ai_cards import (
    all_policies,
    believes,
    card_of,
    five,
    opened,
    play,
    set_players,
)
from tests.test_ai_identity import PRIOR, rebels_gone, rounded, seen, the
from tests.test_ai_skills import asked, option, seat
from tests.skill_case import Router, SkillCase, option as take
from tests.test_stage2_rules import put_equipment, put_hand
from tests.test_ai_wild import five_wild, whole

QUIET_SEAT = {quiet: {"loyalist": 0.066, "rebel": 0.365, "turncoat": 0.569} for quiet in (1, 2, 3, 4)}
"""What a hidden seat is believed after it let k turns of its own pass and nothing else was done (the five-player
game, one loyalist, two rebels and a turncoat among the hidden seats) -- the same at every k: a seat that let one
turn pass lets the next pass about as often whatever it is (``QUIET``), so the turns after the first say
nothing the first did not."""


def laid_out(mode: str, hero: str) -> object:
    """A game of a mode without hidden identities (a duel, 斗地主) with a hero of the wild kingdom at P1 and the dealt
    hand kept: the scenes of the skills that name a seat where there may be nobody to do good to."""
    from pokeshark.engine.gameplay import GameEngine
    from pokeshark.engine.match import create_match, resolve_roster
    from pokeshark.engine.state import GamePhase
    from tests.test_stage2_rules import PassAI
    roster = resolve_roster(mode_id=mode, player_hero_id=hero, seed=20260925, hero_pool="all")
    state = create_match(roster, human_player_ids=frozenset({"P1"}))
    state.players.sort(key=lambda player: (player.player_id != "P1", player.player_id))
    for index, player in enumerate(state.players):
        player.seat_index = index
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = 3
    return GameEngine(state, ai=PassAI())


def at(view, turn: int, current: str):
    """The view at ``turn``, ``current`` being the seat whose turn it is."""
    return replace(view, turn_number=turn, current_player_id=current)


class QuietTests(unittest.TestCase):
    """按兵不动的大概率是内奸: a seat that lets a turn of its own pass without doing anything to another seat is the
    likelier the turncoat (``_by_quiet``).  Until 2026-12-29 nothing was read in what a seat did not do, and these
    numbers were a ruling: on the computer of master a turncoat was quiet in its first turn 33 times in a thousand."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = five()
        cls.lord = cls.engine.observation_for("P1")

    def test_how_many_turns_a_seat_has_had_is_counted_round_the_table_from_the_lord(self):
        turns = lambda view: [turns_taken(view, name) for name in ("P1", "AI1", "AI2", "AI3", "AI4")]
        self.assertEqual(turns(at(self.lord, 1, "P1")), [0, 0, 0, 0, 0])            # the turn that opens the game
        self.assertEqual(turns(at(self.lord, 2, "AI1")), [1, 0, 0, 0, 0])
        self.assertEqual(turns(at(self.lord, 3, "AI2")), [1, 1, 0, 0, 0])
        self.assertEqual(turns(at(self.lord, 6, "P1")), [1, 1, 1, 1, 1])
        self.assertEqual(turns(at(self.lord, 8, "AI2")), [2, 2, 1, 1, 1])
        self.assertEqual(turns(at(self.lord, 18, "AI3")), [4, 4, 4, 3, 3])
        # where a seat has fallen the turns of the living come sooner, and when that began is not told the view: the
        # count is taken between going round every seat and going round the living ones -- and the seat that fell
        # between what every seat gives and nothing (nothing asks of a seat that fell)
        fallen = set_players(self.lord, AI3={"identity": "rebel", "alive": False})
        self.assertEqual(turns(at(fallen, 16, "AI4")), [4, 3, 3, 1, 3])
        self.assertEqual(turns_taken(self.lord, "nobody"), 0)

    def test_a_seat_that_let_its_turn_pass_is_the_likelier_a_turncoat_and_one_that_has_not_had_a_turn_yet_is_unchanged(self):
        third = at(self.lord, 3, "AI2")                   # AI1 has had its turn and did nothing
        after = believes(third)
        self.assertEqual(rounded(after["AI1"]), QUIET_SEAT[1])
        for name in ("AI2", "AI3", "AI4"):
            self.assertEqual(after[name], PRIOR)
        for quiet, belief in QUIET_SEAT.items():
            with self.subTest(quiet=quiet):
                view = at(self.lord, 3 + 5 * (quiet - 1), "AI2")
                self.assertEqual(turns_taken(view, "AI1"), quiet)
                self.assertEqual(rounded(believes(view)["AI1"]), belief)
        # the worth of it: each role's prior weighed by its rate raised as often as turns were let pass
        weights = {"loyalist": 0.25 * QUIET["loyalist"], "rebel": 0.5 * QUIET["rebel"], "turncoat": 0.25 * QUIET["turncoat"]}
        self.assertEqual(QUIET_SEAT[3], rounded({role: weight / sum(weights.values()) for role, weight in weights.items()}))
        # most is said by the first turn (0.25 to 0.57); the turns after it say nothing more, each role letting the
        # next one pass about three times in ten
        self.assertEqual([belief["rebel"] for belief in QUIET_SEAT.values()], [0.365] * 4)

    def test_a_turn_in_which_the_seat_struck_or_helped_another_is_not_a_quiet_turn(self):
        third = at(self.lord, 3, "AI2")
        # a blow at another seat: the turn is not quiet (and what was done to a seat that has shown nothing says nothing else)
        struck = replace(third, public_actions=(PublicActionRecord(2, "AI1", "sha", ("AI2",)),))
        self.assertEqual(believes(struck)["AI1"], PRIOR)
        # help too: what is believed is what the help says alone, with nothing of the quietness -- as at the first turn
        for kind, targets in (("rende", ("AI2",)), ("qingnang", ("P1",))):
            with self.subTest(kind=kind):
                helped = replace(third, public_actions=(PublicActionRecord(2, "AI1", kind, targets),))
                self.assertEqual(believes(helped)["AI1"], believes(replace(helped, turn_number=1))["AI1"])
        # in a later turn only: the first was let pass
        later = replace(third, public_actions=(PublicActionRecord(7, "AI1", "sha", ("AI2",)),))
        self.assertEqual(rounded(believes(at(later, 8, "AI2"))["AI1"]), QUIET_SEAT[1])
        # what leaves no record -- a 桃, the lord's calls -- is not seen
        for kind in ("tao", "jijiang", "hujia"):
            with self.subTest(kind=kind):
                done = replace(third, public_actions=(PublicActionRecord(2, "AI1", kind, ("P1",)),))
                self.assertEqual(rounded(believes(done)["AI1"]), QUIET_SEAT[1])

    def test_a_rebel_and_the_simple_computer_read_nothing_in_it(self):
        third = at(self.lord, 3, "AI2")
        self.assertEqual(simple_beliefs(third)["AI1"], PRIOR)
        rebel = at(self.engine.observation_for("AI2"), 3, "AI2")
        self.assertEqual(rounded(believes(rebel)["AI1"]), {"loyalist": 0.333, "rebel": 0.333, "turncoat": 0.333})
        # a seat whose identity is public or that has fallen says nothing this way
        public = at(five(public=True).observation_for("P1"), 3, "AI2")
        self.assertEqual(believes(public)["AI1"], {"loyalist": 1.0})
        fallen = set_players(third, AI1={"identity": "loyalist", "alive": False})
        self.assertEqual((believes(fallen)["AI1"], rounded(believes(fallen)["AI2"])), ({"loyalist": 1.0}, {"rebel": 0.667, "turncoat": 0.333}))

    def test_what_a_page_marks_a_seat_by_reads_the_quietness_whatever_the_player_is(self):
        """The marks of identity a page sets by the automatic way (``shown_identities``, 2026-12-29) are the computer's inference with
        the one reading put back that the rebel computer leaves out: a rebel AT THE TABLE is shown that a seat let its turn pass -- to
        the lord, a loyalist or the turncoat who plays, the page's beliefs and the computer's are one.  A mark is a reading for the eye:
        nothing is played by it, so the computer's own beliefs are as they were (``believes``).  The values are what
        ``probe_shown_rebel.py`` and ``probe_shown_rebel2.py`` of the round's folder printed."""
        alike = {"loyalist": 0.333, "rebel": 0.333, "turncoat": 0.333}
        """What a rebel believes of each of the three seats hidden to him before anything is read: a loyalist, a rebel and a turncoat."""
        quiet = {"loyalist": 0.08, "rebel": 0.223, "turncoat": 0.696}
        """The same seat after it let one turn of its own pass: each share weighed by ``QUIET``."""
        hidden = lambda view, viewer: {name: rounded(held) for name, held in view.items() if name != "P1" and name != viewer}
        # the third turn: AI1 has had its turn and did nothing
        for viewer in ("AI2", "AI3"):                   # the rebels
            view = at(self.engine.observation_for(viewer), 3, "AI2")
            self.assertEqual(hidden(shown_identities(view), viewer), {"AI1": quiet, **{name: alike for name in ("AI2", "AI3", "AI4") if name != viewer}})
            self.assertEqual(hidden(believes(view), viewer), {name: alike for name in ("AI1", "AI2", "AI3", "AI4") if name != viewer})
            self.assertEqual(hidden(simple_beliefs(view), viewer), {name: alike for name in ("AI1", "AI2", "AI3", "AI4") if name != viewer})
        for viewer, held in (("P1", {"AI1": QUIET_SEAT[1], "AI2": PRIOR, "AI3": PRIOR, "AI4": PRIOR}),
                             ("AI1", {"AI2": {"rebel": 0.667, "turncoat": 0.333}, "AI3": {"rebel": 0.667, "turncoat": 0.333}, "AI4": {"rebel": 0.667, "turncoat": 0.333}}),
                             ("AI4", {"AI1": {"loyalist": 0.153, "rebel": 0.847}, "AI2": {"loyalist": 0.333, "rebel": 0.667}, "AI3": {"loyalist": 0.333, "rebel": 0.667}})):
            view = at(self.engine.observation_for(viewer), 3, "AI2")
            self.assertEqual((shown_identities(view) == believes(view), hidden(shown_identities(view), viewer)), (True, held), viewer)
        # the eighth turn: every seat has had one and AI1, AI3 and AI4 let it pass -- read of each by the rebels' page
        for viewer in ("AI2", "AI3"):
            view = at(self.engine.observation_for(viewer), 8, "AI2")
            self.assertEqual(hidden(shown_identities(view), viewer), {name: quiet for name in ("AI1", "AI2", "AI3", "AI4") if name != viewer})
            self.assertEqual(hidden(believes(view), viewer), {name: alike for name in ("AI1", "AI2", "AI3", "AI4") if name != viewer})
        loyalist = at(self.engine.observation_for("AI1"), 8, "AI2")   # the loyalist's: the computer's own, which reads it too
        self.assertEqual((shown_identities(loyalist) == believes(loyalist), hidden(shown_identities(loyalist), "AI1")),
                         (True, {"AI2": {"rebel": 0.391, "turncoat": 0.609}, "AI3": {"rebel": 0.391, "turncoat": 0.609}, "AI4": {"rebel": 0.391, "turncoat": 0.609}}))
        # a seat whose identity is public, and the simple computer, say nothing this way
        public = at(five(public=True).observation_for("P1"), 3, "AI2")
        self.assertEqual(shown_identities(public), believes(public))

    def test_the_lord_leaves_such_a_seat_alone_and_the_loyalist_may_strike_it(self):
        eighth = at(self.lord, 8, "AI2")                  # AI1 has let two turns pass, AI3 and AI4 one
        beliefs = believes(eighth)
        self.assertEqual((rounded(beliefs["AI1"]), rounded(beliefs["AI3"])), (QUIET_SEAT[2], QUIET_SEAT[1]))
        lord = the(eighth, "P1")
        self.assertEqual([is_against(eighth, lord, the(eighth, name), beliefs) for name in ("AI1", "AI3")], [False, False])
        thirteenth = at(self.lord, 13, "AI2")             # three turns: 0.57 the turncoat still, and a rebel may be: the lord waits for his loyalist to fall
        self.assertEqual((round(believes(thirteenth)["AI1"]["turncoat"], 2), is_against(thirteenth, the(thirteenth, "P1"), the(thirteenth, "AI1"), believes(thirteenth))),
                         (0.57, False))
        self.assertEqual(card_score(eighth, play("sha", card_of("sha", "hearts"), "AI3"), beliefs), DECLINED)
        # the loyalist: one rebel in three may be struck (LOYALIST_BAR), and so is a seat that let a turn pass -- the
        # likelier the turncoat (0.61), but a rebel 0.39: one that found nothing to strike with
        loyalist = at(self.engine.observation_for("AI1"), 8, "AI2")
        self.assertEqual((rounded(believes(loyalist)["AI3"]), is_against(loyalist, the(loyalist, "AI1"), the(loyalist, "AI3"), believes(loyalist))),
                         ({"rebel": 0.391, "turncoat": 0.609}, True))
        self.assertEqual(card_score(loyalist, play("sha", card_of("sha", "hearts"), "AI3", by="AI1"), believes(loyalist)), 65)

class StrengthTests(unittest.TestCase):
    """场况: the strength of a seat and of a side, and the two rules that go by it (the turncoat's and the rebels')."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.table = five(public=True)
        cls.view = seat(cls.table.observation_for("P1"))

    def test_a_seat_s_strength_is_its_vigour_and_armour_a_hand_to_eight_cards_and_what_it_wears(self):
        seat = replace(the(self.view, "AI2"), hp=4, max_hp=4, hand_count=0, equipment_card_ids=(), armour=0.0)
        self.assertEqual([seat_strength(replace(seat, alive=False)), seat_strength(seat), seat_strength(replace(seat, armour=1.0))], [0.0, 4.0, 5.0])
        self.assertEqual([seat_strength(replace(seat, hand_count=count)) for count in (2, 8, 12)], [4.8, 7.2, 7.2])
        self.assertEqual(seat_strength(replace(seat, equipment_card_ids=("card:a", "card:b"))), 4.8)

    def test_a_side_s_strength_is_the_sum_over_its_seats_weighed_by_how_surely_each_is_of_it(self):
        whole = {name: {"hp": 4, "max_hp": 4, "hand_count": 4} for name in ("P1", "AI1", "AI2", "AI3", "AI4")}
        table = set_players(self.view, **whole)           # every seat 5.6
        beliefs = believes(table)
        self.assertEqual((side_strength(table, beliefs, "lord side"), side_strength(table, beliefs, "rebel"), side_strength(table, beliefs, "turncoat")),
                         (11.2, 11.2, 5.6))               # two seats each, and the turncoat's one
        # a hidden seat counts by how surely it is believed of the side: the loyalist three in four, the turncoat one in two a rebel and one in four a loyalist
        mixed = {**beliefs, "AI1": {"loyalist": 0.75, "rebel": 0.25}, "AI4": {"loyalist": 0.25, "rebel": 0.5, "turncoat": 0.25}}
        self.assertEqual(tuple(round(side_strength(table, mixed, side), 3) for side in ("lord side", "rebel", "turncoat")), (11.2, 15.4, 1.4))               # the lord's 5.6, three quarters and a quarter of a seat; two seats and a quarter and a half; a quarter

    def test_the_turncoat_goes_for_the_stronger_side_the_loyalist_where_the_lord_s_side_is_no_weaker(self):
        even = set_players(self.view, **{name: {"hp": 4, "max_hp": 4, "hand_count": 4} for name in ("P1", "AI1", "AI2", "AI3", "AI4")})
        beliefs = believes(even)
        self.assertEqual(turncoat_hunts(even, beliefs), frozenset({"loyalist"}))          # 主+忠 >= 反: 先攻击忠
        stronger = set_players(even, P1={"hand_count": 0})
        self.assertEqual(turncoat_hunts(stronger, beliefs), frozenset({"rebel"}))          # the lord's side the weaker: 攻击反
        # where the lord's side is the stronger and no loyalist is left to hurt, the rebels are what stands between
        # the turncoat and the lord (until 2026-12-29 it sat still there, and the game ran to its limit of turns)
        hidden = set_players(opened(five()).observation_for("P1"), AI1={"identity": "loyalist", "alive": False})
        self.assertEqual(_roles_left(hidden), {"lord": 0, "loyalist": 0, "rebel": 2, "turncoat": 1})
        no_loyalist = set_players(even, AI1={"alive": False, "identity": "loyalist"}, AI2={"hp": 1, "hand_count": 0}, AI3={"hp": 1, "hand_count": 0})
        self.assertEqual(turncoat_hunts(no_loyalist, beliefs), frozenset({"rebel"}))
        # in the worth of its cards: the turncoat's 杀 goes where it hunts -- at the loyalist where the lord's side is
        # no weaker (here 10.6 against 10.2), at a rebel where the lord is down to three vigour (8.6)
        turncoat = self.table.observation_for("AI4")
        red = lambda target: play("sha", card_of("sha", "hearts"), target, by="AI4")
        rebels_stronger = set_players(turncoat, P1={"hp": 3})
        self.assertEqual((card_score(turncoat, red("AI1"), beliefs), card_score(turncoat, red("AI2"), beliefs)), (72, DECLINED))
        self.assertEqual((card_score(rebels_stronger, red("AI1"), beliefs), card_score(rebels_stronger, red("AI2"), beliefs)), (DECLINED, 72))
        # and the lord never while anybody else lives
        self.assertEqual((card_score(turncoat, red("P1"), beliefs), card_score(rebels_stronger, red("P1"), beliefs)), (DECLINED, DECLINED))
        self.assertEqual(A_TURNCOAT_FIRST, 12)

    def test_the_rebels_rush_the_lord_unless_the_loyalist_is_made_out_and_the_lord_s_side_no_weaker(self):
        hidden = opened(five(public=False))
        rebel = seat(hidden.observation_for("AI2"))       # the lord 5.0 (nothing in hand), every other seat 5.6
        own = the(rebel, "AI2")
        nothing = {**role_priors(rebel), "P1": {"lord": 1.0}, "AI2": {"rebel": 1.0}}
        self.assertEqual(rushes_the_lord(rebel, own, nothing), True)
        made_out = {**nothing, "AI1": {"loyalist": THE_LOYALIST_KNOWN, "rebel": 1 - THE_LOYALIST_KNOWN, "turncoat": 0.0}}
        self.assertEqual((round(side_strength(rebel, made_out, "lord side"), 3), round(side_strength(rebel, made_out, "rebel"), 3)), (12.093, 11.573))
        self.assertEqual(rushes_the_lord(rebel, own, made_out), False)          # the rebels cannot out-fight the two of them
        under = {**nothing, "AI1": {"loyalist": THE_LOYALIST_KNOWN - 0.001, "rebel": 1 - THE_LOYALIST_KNOWN + 0.001, "turncoat": 0.0}}
        self.assertEqual(rushes_the_lord(rebel, own, under), True)
        # the lord near his end is rushed whatever the table says (his side 12.29 against the rebels' 11.57 with
        # eight cards in his hand), and where the rebels are no weaker
        self.assertEqual([rushes_the_lord(scene, own, made_out) for scene in (set_players(rebel, P1={"hp": RUSH_AT, "hand_count": 8}),
                                                                              set_players(rebel, P1={"hand_count": 8}))], [True, False])
        sure = {**nothing, "AI1": {"loyalist": 0.9, "rebel": 0.1, "turncoat": 0.0}, "AI3": {"rebel": 1.0}, "AI4": {"rebel": 1.0}}
        self.assertEqual((round(side_strength(rebel, sure, "rebel"), 3), rushes_the_lord(rebel, own, sure)), (17.36, True))
        steady = {**sure, "AI3": role_priors(rebel)["AI3"], "AI4": role_priors(rebel)["AI4"]}
        self.assertEqual(rushes_the_lord(rebel, own, steady), False)
        # in the worth of a 杀 (``_goes_first``): the lord 25 the more where he is rushed; the loyalist made out THE_LOYALIST_FIRST by how surely, and the lord nothing the more
        lord, loyalist = the(rebel, "P1"), the(rebel, "AI1")
        goes = lambda beliefs, target: _goes_first(rebel, own, target, beliefs, 25)
        self.assertEqual([goes(sure, target) for target in (lord, loyalist)], [25, 0])
        self.assertEqual([goes(steady, target) for target in (lord, loyalist)], [0, round(THE_LOYALIST_FIRST * 0.9)])

    def test_whom_the_computer_may_do_good_to(self):
        public = five(public=True)
        lord = public.observation_for("P1")
        self.assertEqual([may_help(lord, the(lord, "P1"), the(lord, name), believes(lord)) for name in ("P1", "AI1", "AI2", "AI4")],
                         [True, True, False, False])
        # the turncoat: the lord while a rebel lives (his fall is its loss), and nobody else -- the lord too once they are alone
        turncoat = public.observation_for("AI4")
        beliefs = believes(turncoat)
        self.assertEqual([may_help(turncoat, the(turncoat, "AI4"), the(turncoat, name), beliefs) for name in ("AI4", "P1", "AI1", "AI2")],
                         [True, True, False, False])
        alone = set_players(turncoat, AI1={"alive": False}, AI2={"alive": False}, AI3={"alive": False})
        self.assertEqual(may_help(alone, the(alone, "AI4"), the(alone, "P1"), beliefs), False)
        # a hidden seat more than half on the computer's side, and not one believed half
        hidden = opened(five(public=False)).observation_for("P1")
        self.assertEqual([may_help(hidden, the(hidden, "P1"), the(hidden, "AI1"), {"AI1": {"loyalist": share, "rebel": 1 - share}})
                          for share in (0.51, 0.5, 0.49)], [True, False, False])


class GoodToFriendsBadToFoesTests(unittest.TestCase):
    """A card's effect is good or bad by whom it lands on (the user's first point).  Until 2026-12-29 火攻 was worth
    14 at whoever was named, a 铁索连环 was laid on the first seat named, and a sweep was held back only where a
    friend might die of it."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.table = five(public=True)
        cls.view = seat(cls.table.observation_for("P1"))

    def test_a_fire_attack_is_worth_the_wound_by_the_chance_of_the_suit_and_never_at_a_friend_or_an_empty_hand(self):
        engine = five(public=True)
        fire = put_hand(engine, "P1", "fire_attack")
        for suit in ("hearts", "diamonds", "spades"):
            put_hand(engine, "P1", "sha", suit=suit)
        three = seat(engine.observation_for("P1"))           # the other cards are of three suits: three chances in four
        one_engine = five(public=True)
        one_fire = put_hand(one_engine, "P1", "fire_attack")
        put_hand(one_engine, "P1", "jiu", suit="clubs")
        put_hand(one_engine, "P1", "sha", suit="clubs")
        one = seat(one_engine.observation_for("P1"))         # of one suit: one in four
        aimed = lambda view, card, target: play("fire_attack", card, target)
        # the simple computer does not count the suits of its hand: half the wound (FIRE_ATTACK_SURE)
        self.assertEqual([card_score(view, aimed(view, card, "AI2")) for view, card in ((three, fire), (one, one_fire))], [30, 30])
        self.assertEqual([card_score(view, aimed(view, card, "AI2"), believes(view)) for view, card in ((three, fire), (one, one_fire))],
                         [37, 23])                          # 30 x 3/4 and 30 x 1/4, the rebel's 12 and his 3 for his skill
        self.assertEqual((card_score(three, aimed(three, fire, "AI1")), card_score(three, aimed(three, fire, "P1"))), (DECLINED, DECLINED))
        self.assertEqual(card_score(set_players(three, AI2={"hand_count": 0}), aimed(three, fire, "AI2")), DECLINED)     # nothing to show

    def test_the_chain_is_laid_on_a_seat_against_the_computer_and_a_friend_is_freed_of_a_delayed_trick(self):
        chain = play("iron_chain", card_of("iron_chain"), "AI2")
        self.assertEqual((card_score(self.view, chain), card_score(self.view, play("iron_chain", card_of("iron_chain"), "AI1"))), (6, DECLINED))
        # 兵粮寸断 hurts: a friend is freed of it, and it is answered like the 乐不思蜀
        starved = set_players(self.view, AI1={"judgment_card_ids": (card_of("bingliang"),)})
        self.assertEqual(card_score(starved, play("dismantle", card_of("dismantle"), "AI1")), 40)
        lord_starved = set_players(self.view, P1={"judgment_card_ids": (card_of("bingliang"),)})
        self.assertEqual(card_score(lord_starved, play("steal", card_of("steal"), "P1")), 40)
        by_a_loyalist = set_players(seat(self.table.observation_for("AI1")), P1={"judgment_card_ids": (card_of("bingliang"),)})
        self.assertEqual(card_score(by_a_loyalist, play("steal", card_of("steal"), "P1", by="AI1")), 40)

    def test_nothing_is_broken_on_an_enemy_whose_only_card_is_the_trick_that_hurts_it(self):
        indulged = set_players(self.view, AI2={"hand_count": 0, "judgment_card_ids": (card_of("indulgence"),)})
        self.assertEqual((card_score(indulged, play("dismantle", card_of("dismantle"), "AI2")), card_score(indulged, play("steal", card_of("steal"), "AI2"))),
                         (DECLINED, DECLINED))            # until 2026-12-29 the card was played and the prompt then named the judgement area
        armed = set_players(self.view, AI2={"hand_count": 0, "equipment_card_ids": (card_of("bagua_formation"),)})
        self.assertEqual(card_score(armed, play("dismantle", card_of("dismantle"), "AI2")), 61)
        # the rebel's: the lord where the rebels rush him, as any blow at him
        rebel = self.table.observation_for("AI2")
        self.assertEqual((card_score(rebel, play("dismantle", card_of("dismantle"), "P1")), card_score(rebel, play("steal", card_of("steal"), "P1"))), (65, 75))

    def test_no_sweep_where_a_seat_on_the_computer_s_side_near_its_end_can_hardly_answer(self):
        empty = {name: {"hand_count": 0} for name in ("AI1", "AI2", "AI3", "AI4")}
        sweep = lambda view, by="P1": card_score(view, play("barbarians", by=by), believes(view))
        self.assertEqual(sweep(set_players(self.view, **empty)), 74)
        for vigour in (FRIEND_AT_RISK, 1):
            with self.subTest(loyalist_at=vigour):
                self.assertEqual(sweep(set_players(self.view, **{**empty, "AI1": {"hp": vigour, "hand_count": 0}})), DECLINED)
        self.assertEqual(sweep(set_players(self.view, **{**empty, "AI1": {"hp": FRIEND_AT_RISK + 1, "hand_count": 0}})), 60)   # three vigour: taken, and counted half as much again
        # the guard itself: a seat believed on the computer's side more than not, near its end, with the wound more likely than not
        wounds = lambda player: 1.0
        friend = set_players(self.view, **empty)
        own, beliefs = the(friend, "P1"), believes(friend)
        self.assertEqual(_sweep_kills_a_friend(friend, own, beliefs, wounds), False)     # the loyalist whole, though he cannot answer
        at_risk = set_players(friend, AI1={"hp": FRIEND_AT_RISK})
        self.assertEqual([_sweep_kills_a_friend(at_risk, own, beliefs, wounds),
                          _sweep_kills_a_friend(at_risk, own, beliefs, lambda player: FRIEND_MAY_DIE - 0.001),
                          _sweep_kills_a_friend(set_players(friend, AI2={"hp": 1}), own, beliefs, wounds)],
                         [True, False, False])            # a rebel at its last vigour is no friend of the lord's
        # a rebel's fellow rebel, and -- to a turncoat -- the lord while a rebel lives
        rebels = set_players(self.table.observation_for("AI2"), **{**empty, "AI3": {"hp": FRIEND_AT_RISK, "hand_count": 0}})
        self.assertEqual((sweep(rebels), sweep(set_players(self.table.observation_for("AI2"), **empty))), (DECLINED, 74))
        turncoat = set_players(self.table.observation_for("AI4"), **{name: {"hand_count": 0} for name in ("AI1", "AI2", "AI3")}, P1={"hand_count": 0, "hp": 2})
        self.assertEqual((sweep(turncoat, "AI4"), sweep(set_players(turncoat, P1={"hand_count": 4, "hp": 4}), "AI4")), (DECLINED, 90))

    def test_a_window_of_nullification_does_good_to_no_seat_but_the_computer_s_side_and_hurts_none_it_may_not_hurt(self):
        engine = five(public=True)
        (card,) = [put_hand(engine, "P1", "negate")]
        view = seat(engine.observation_for("P1"))

        def window(target, kind, cancelled=False, scene=None):
            return by_rule(scene or view, asked("nullification", option("pass", "pass"), option(f"negate:{card}", "negate", card),
                                                target_id=target, trick_kind_id=kind, cancelled=cancelled, trick_card_id=None))

        negates = (f"negate:{card}", "negates_what_is_worth_more_than_the_card_kept")
        restores = (f"negate:{card}", "restores_what_is_worth_more_than_the_card_kept")
        not_mine = ("pass", "the_seat_the_card_would_do_good_to_is_not_on_the_computer_s_side")
        not_to_be_hurt = ("pass", "the_seat_the_card_would_hurt_may_not_be_hurt")
        # what hurts a seat against the computer is let go (a 顺手牵羊 on a rebel lands), and brought back where it was answered
        self.assertEqual((window("AI2", "steal"), window("AI2", "steal", True), window("AI2", "indulgence", True)), (not_mine, restores, restores))
        # ...and nothing is spent to do him good: not to bring his draw back, nor to take the 乐不思蜀 off him, though
        # the worth would say so (until 2026-12-29: two cards not seen, 12 against the card's 8)
        self.assertEqual((window("AI2", "draw_two", True), window("AI2", "indulgence")), (not_mine, not_mine))
        # a friend: the trick that hurts him is answered, the one that does him good brought back, and none takes the good off him
        self.assertEqual((window("AI1", "indulgence"), window("AI1", "draw_two", True)), (negates, restores))
        self.assertEqual((window("AI1", "indulgence", True), window("AI1", "draw_two"), window("AI1", "steal", True)), (not_to_be_hurt,) * 3)
        # the two tricks of the 军争篇 hurt like the rest (since 2026-12-29: a window over either was worth nothing)
        self.assertEqual((window("AI1", "bingliang"), window("P1", "bingliang"), window("AI1", "fire_attack")), (negates,) * 3)
        self.assertEqual((window("AI2", "bingliang"), window("AI4", "bingliang"), window("AI1", "bingliang", True), window("AI1", "fire_attack", True)),
                         (not_mine, not_mine, not_to_be_hurt, not_to_be_hurt))
        # the turncoat: against the lord's side only once no rebel lives -- his draw is left alone, and not brought back
        self.assertEqual((window("AI4", "draw_two"), window("AI4", "draw_two", True)), (not_to_be_hurt, not_mine))
        rebels_fallen = set_players(view, AI2={"alive": False, "identity": "rebel"}, AI3={"alive": False, "identity": "rebel"})
        self.assertEqual((window("AI4", "draw_two", scene=rebels_fallen), window("AI4", "steal", True, scene=rebels_fallen)), (negates, restores))

class TheCardThatFreesTheLordTests(unittest.TestCase):
    """A 过河拆桥 or a 顺手牵羊 laid on the lord says less of the seat that did it, the more surely that seat is a
    loyalist already: his loyalist plays it to take a 乐不思蜀 off him (``_MAY_FREE_THE_LORD``).  Until 2026-12-29
    it was read as a rebel's doing, and the lord went for the loyalist that had just freed him."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.lord = opened(five()).observation_for("P1")

    def after_help(self, times: int, kind: str = "steal"):
        helped = self.lord
        for _ in range(times):
            helped = seen(helped, "AI3", "qingnang", "P1")
        freed = seen(helped, "AI3", kind, "P1")
        return believes(helped)["AI3"], believes(freed)["AI3"], is_against(freed, the(freed, "P1"), the(freed, "AI3"), believes(freed))

    def test_at_the_prior_it_is_nearly_a_rebel_s_doing_and_after_helping_the_lord_twice_the_seat_stays_his_loyalist(self):
        self.assertEqual((rounded(believes(seen(self.lord, "AI3", "steal", "P1"))["AI3"]), rounded(believes(seen(self.lord, "AI3", "dismantle", "P1"))["AI3"])),
                         ({"loyalist": 0.011, "rebel": 0.87, "turncoat": 0.119},) * 2)     # a blow: 0.003, 0.915, 0.082
        once, twice = self.after_help(1), self.after_help(2)
        self.assertEqual((rounded(once[0]), rounded(once[1])), ({"loyalist": 0.714, "rebel": 0.018, "turncoat": 0.268}, {"loyalist": 0.489, "rebel": 0.05, "turncoat": 0.46}))
        self.assertEqual((rounded(twice[0]), rounded(twice[1])), ({"loyalist": 0.811, "rebel": 0.002, "turncoat": 0.186}, {"loyalist": 0.7, "rebel": 0.005, "turncoat": 0.295}))
        self.assertEqual((once[2], twice[2]), (False, False))
        # only on the lord: at a rebel that struck him the card is read like a blow -- a seat that strikes a rebel is
        # the likelier a loyalist or the turncoat, as a 杀 at him says
        struck_lord = seen(self.lord, "AI2", "sha", "P1")
        by_kill, by_card = (rounded(believes(seen(struck_lord, "AI3", kind, "AI2"))["AI3"]) for kind in ("sha", "steal"))
        self.assertEqual((by_kill, by_card), ({"loyalist": 0.615, "rebel": 0.135, "turncoat": 0.25}, {"loyalist": 0.615, "rebel": 0.135, "turncoat": 0.25}))

    def test_a_rebel_that_struck_the_lord_is_not_made_a_loyalist_by_it(self):
        struck = seen(self.lord, "AI3", "sha", "P1")
        after = believes(seen(struck, "AI3", "steal", "P1"))["AI3"]
        self.assertEqual(rounded(after), {"loyalist": 0.0, "rebel": 0.984, "turncoat": 0.016})
        end = rebels_gone(self.lord)
        lord_ = seen(end, "AI4", "sha", "AI1")
        freed = seen(lord_, "AI4", "dismantle", "P1")
        # the turncoat that turned on the loyalist (0.705) and then breaks a card on the lord: read against, and struck
        beliefs_ = believes(freed)
        self.assertGreater(beliefs_["AI4"]["turncoat"], 0.7)
        self.assertEqual(is_against(freed, the(freed, "P1"), the(freed, "AI4"), beliefs_), True)


class PromptsThatNameASeatTests(unittest.TestCase):
    """A question of a skill that asks for a seat goes by whom the computer may hurt or help, whatever the skill's
    hint says of it (``ai._by_hint``): until 2026-12-29 an enemy was the seat least on the computer's side -- and
    where every seat offered was a friend, friends were named (the lord set his 杀 on his own loyalist)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.table = five(public=True)
        cls.view = seat(cls.table.observation_for("P1"))

    def test_an_enemy_is_a_seat_the_computer_may_hurt_and_where_there_is_none_and_a_way_out_it_passes(self):
        view = self.view
        pick = {"pick": "enemy", "optional": True}
        seats = lambda *names, hint=pick: asked("t:seats", option("pass", "pass"), *(option(f"target:{name}", "target", name) for name in names), ai=hint)
        self.assertEqual(_simple_option(view, seats("AI1", "AI2")), ("target:AI2", "skill_hint"))
        self.assertEqual(_simple_option(view, seats("AI1")), ("pass", "skill_hint"))
        # a card among the seats is no seat: never named for one (the hint's pick of a seat is asked of a place that
        # offers cards too)
        card_among = asked("t:seats", option("pass", "pass"), option("discard:card:1", "discard", "card:1"), option("target:AI2", "target", "AI2"), ai=pick)
        self.assertEqual((_simple_option(view, card_among), _simple_option(view, asked("t:seats", option("pass", "pass"), option("discard:card:1", "discard", "card:1"), ai=pick))),
                         (("target:AI2", "skill_hint"), ("pass", "skill_hint")))
        # where it has to name one: the least on its own side -- the lord last of all -- and of those it may hurt the weaker first
        forced = {"pick": "enemy"}
        self.assertEqual(_simple_option(view, asked("t:seats", option("target:AI1", "target", "AI1"), option("target:P1", "target", "P1"), ai=forced)),
                         ("target:AI1", "skill_hint"))
        hidden = seat(opened(five()).observation_for("P1"))   # a hidden seat at the prior (one in four on the lord's side) before the lord
        self.assertEqual(_simple_option(hidden, asked("t:seats", option("target:P1", "target", "P1"), option("target:AI3", "target", "AI3"), ai=forced)),
                         ("target:AI3", "skill_hint"))
        self.assertEqual(_simple_option(set_players(view, AI3={"hp": 2}), asked("t:seats", option("target:AI2", "target", "AI2"), option("target:AI3", "target", "AI3"), ai=forced)),
                         ("target:AI3", "skill_hint"))
        # so many to name: as many as it may hurt, and no more friends than it must name
        two = {"pick": "enemy", "optional": True, "count": 2}
        self.assertEqual(_simple_option(view, asked("t:seats", option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"), option("target:AI3", "target", "AI3"), least=0, most=2, ai=two)),
                         (("target:AI2", "target:AI3"), "skill_hint"))
        self.assertEqual(_simple_option(view, asked("t:seats", option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"), least=2, most=2, ai=two)),
                         (("target:AI2", "target:AI1"), "skill_hint"))

    def test_an_ally_is_a_seat_the_computer_may_do_good_to_wounded_first_and_itself_when_itself_is_asked_for(self):
        view = self.view
        ally = {"pick": "ally", "optional": True}
        self.assertEqual(_simple_option(set_players(view, AI1={"hp": 2}), asked("t:seats", option("pass", "pass"), option("target:AI1", "target", "AI1"),
                                                                             option("target:P1", "target", "P1"), ai=ally)),
                         ("target:AI1", "skill_hint"))
        self.assertEqual(_simple_option(view, asked("t:seats", option("pass", "pass"), option("target:AI2", "target", "AI2"), option("target:AI3", "target", "AI3"), ai=ally)),
                         ("pass", "skill_hint"))
        # where it has to name one and no friend is offered: the one most against it (a rebel here is nobody's ally but a rebel's)
        self.assertEqual(_simple_option(view, asked("t:seats", option("target:AI2", "target", "AI2"), option("target:AI3", "target", "AI3"), ai={"pick": "ally"})),
                         ("target:AI2", "skill_hint"))
        self.assertEqual(_simple_option(view, asked("t:seats", option("target:AI1", "target", "AI1"), option("target:P1", "target", "P1"), ai={"pick": "self"})),
                         ("target:P1", "skill_hint"))
        # every way the computer is made answers the same, and by the beliefs it was given (the simple computer's: who struck the lord)
        loyalist_wounded = set_players(view, AI1={"hp": 2})
        request = asked("t:seats", option("pass", "pass"), option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"), ai=ally)
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(policy.choose_option(loyalist_wounded, request), "target:AI1")
                self.assertEqual(policy.option_decisions[-1].reason, "skill_hint")

    def test_the_rule_of_the_kind_is_asked_before_the_hint_of_the_skill(self):
        """``ai._wild_answer`` stands before ``_by_hint``: until 2026-12-29 the hint took every kind whose pick it
        knew, and the rules written for those kinds in #33 were never reached in a game."""
        view = set_players(self.view, AI3={"hp": 1})
        extra = asked("zashua:extra", option("pass", "pass"), option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"),
                      option("target:AI3", "target", "AI3"), least=0, most=2, ai={"pick": "enemy", "optional": True, "count": 2})
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertEqual(policy.choose_option(view, extra), ("target:AI3", "target:AI2"))
                self.assertEqual(policy.option_decisions[-1].reason, "the_seats_against_it")      # the rule's word, not the hint's
        # and by the beliefs the difficulty holds, not by others read again: the simple computer's 杂耍 asks only who struck the lord
        hidden = set_players(seat(opened(five()).observation_for("P1")), AI3={"hp": 1})
        struck = seen(hidden, "AI3", "sha", "P1")
        request = asked("t:seats", option("pass", "pass"), option("target:AI1", "target", "AI1"), option("target:AI3", "target", "AI3"), ai={"pick": "enemy", "optional": True})
        self.assertEqual(_simple_option(struck, request), ("target:AI3", "skill_hint"))
        self.assertEqual(_by_hint(struck, request, {"pick": "enemy", "optional": True}, role_priors(struck)), "pass")


class WildSkillTests(unittest.TestCase):
    """The skills of the wild kingdom that do good or bad to a seat name one by whose side it is on (``ai_wild``):
    until 2026-12-29 月光 was started wherever anybody was wounded, 辉光 wherever it was, 妖吻 healed a rebel for a
    rebel, and 亚空's card was paid before the computer knew whom the 杀 was aimed at."""

    WILD = ("loyalist", "rebel", "turncoat", "rebel", "lord")
    """``five_wild`` zips the roles over the seats as create_match laid them out (AI1, AI3, AI4, AI2, P1): P1 the
    lord, AI1 his loyalist, AI2 and AI3 rebels, AI4 the turncoat -- all public."""

    def table(self, hero: str, roles: tuple[str, ...] | None = None):
        engine = whole(five_wild(hero, roles=roles or self.WILD))
        for player in engine.state.players:              # every seat whole (``whole`` knows the lord's extra vigour by the deal, not by the roles)
            player.max_hp = 4
        return engine

    def test_the_moon_is_laid_only_where_there_is_a_seat_to_do_good_to(self):
        engine = self.table("clefable")
        moon = lambda who: GameAction("skill:yueguang", "yueguang", ActionIntent(who, skill_id="yueguang"))
        worth = lambda view, who: wild_score(view, moon(who), believes(view), ())
        lord = engine.observation_for("P1")
        self.assertEqual((worth(lord, "P1"), worth(set_players(lord, AI1={"hp": 2}), "P1")), (4, 9))
        self.assertEqual(worth(engine.observation_for("AI4"), "AI4"), 4)             # the turncoat: the lord is its own while a rebel lives
        rebel = engine.observation_for("AI2")
        self.assertEqual((worth(set_players(rebel, AI3={"alive": False, "identity": "rebel"}), "AI2"), worth(rebel, "AI2")), (DECLINED, 4))
        # a duel: the moon names ANOTHER seat and does it good whichever way the judgement goes, and there is nobody
        # to name but the enemy -- not laid, wounded or whole (worth 9 on the computer of master, which then named
        # the enemy; offered 477 times in 300 duels of the simple computer, never taken since)
        duel = laid_out("duel", "clefable").observation_for("P1")
        self.assertEqual([(player.player_id, player.identity) for player in duel.players][1:], [("AI1", None)])
        self.assertEqual((worth(duel, "P1"), worth(set_players(duel, P1={"hp": 2}), "P1")), (DECLINED, DECLINED))

    def test_the_shine_feeds_a_friend_and_where_there_is_none_strikes_a_seat_against_it(self):
        engine = self.table("shaymin")
        shine = lambda who: GameAction("skill:huiguang", "huiguang", ActionIntent(who, skill_id="huiguang"))
        worth = lambda view, who: wild_score(view, shine(who), believes(view), ())
        lord = engine.observation_for("P1")
        self.assertEqual((worth(lord, "P1"), worth(engine.observation_for("AI4"), "AI4")), (11, 11))
        rebel = set_players(engine.observation_for("AI2"), AI3={"alive": False, "identity": "rebel"})
        self.assertEqual(worth(rebel, "AI2"), 6)
        alone = set_players(engine.observation_for("AI2"), AI3={"alive": False, "identity": "rebel"}, P1={"alive": False, "identity": "lord"},
                           AI1={"alive": False, "identity": "loyalist"}, AI4={"alive": False, "identity": "turncoat"})
        self.assertEqual(worth(alone, "AI2"), DECLINED)
        what = asked("huiguang:what", option("ziyang", "branch"), option("zhankai", "branch"))
        self.assertEqual((wild_answer(lord, what), wild_answer(rebel, what)), (("ziyang", "feeds_a_seat_on_its_side"), ("zhankai", "strikes_a_seat_against_it")))
        # 斗地主 with the computer the landlord between two peasants: nobody to feed, and the shine is still worth the strike
        landlord = laid_out("two_heroes", "shaymin").observation_for("P1")
        self.assertEqual([(player.player_id, player.identity) for player in landlord.players][1:], [("AI1", "peasant"), ("AI2", "peasant")])
        self.assertEqual((worth(landlord, "P1"), wild_answer(landlord, what)), (6, ("zhankai", "strikes_a_seat_against_it")))

    def test_the_kiss_is_offered_only_where_a_seat_on_its_side_is_wounded(self):
        engine = self.table("comfey")
        view = seat(engine.observation_for("P1"))
        offer = asked("yaowen", option("pass", "pass"), option("yes", "yes"))
        yes, no = ("yes", "a_wounded_seat_on_its_side_or_a_card_from_the_seat_it_struck"), ("pass", "every_wounded_seat_is_against_it")
        self.assertEqual((wild_answer(view, offer), wild_answer(set_players(view, AI2={"hp": 2}), offer)), (no, no))
        self.assertEqual((wild_answer(set_players(view, AI1={"hp": 2}), offer), wild_answer(set_players(view, P1={"hp": 2}), offer)), (yes, yes))
        cost = asked("yaowen:cost", option("pass", "pass"), option("discard:card:1", "discard", "card:1"),
                     ai={"pick": "least", "categories": ["discard"], "optional": True, "use": True, "count": 1})
        self.assertEqual((wild_answer(view, cost), wild_answer(set_players(view, P1={"hp": 2}), cost), wild_answer(set_players(view, AI2={"hp": 2}), cost)),
                         (("pass", "no_wounded_seat_on_its_side"),) * 3)     # another seat's vigour only, and a friend's: a rebel's is not paid for
        self.assertEqual(wild_answer(set_players(view, AI1={"hp": 2}), cost), None)              # the card: the least kept, as the hint says
        # the seat that took the blow chooses: a friend of the hero's lets him heal, one against him hands a card over
        choose = asked("ask:yaowen:choose", option("give", "give"), option("heal", "heal"))
        self.assertEqual((wild_answer(replace(view, current_player_id="AI1"), choose), wild_answer(replace(view, current_player_id="AI2"), choose)),
                         (("heal", "lets_a_seat_on_its_side_bring_back_a_vigour"), ("give", "a_card_costs_less_than_a_vigour_of_a_seat_against_it")))

    def test_the_card_that_moves_a_kill_is_paid_only_to_take_it_off_a_friend_and_put_it_on_a_seat_against_the_computer(self):
        """The computer is the loyalist here, between the lord (AI1) and the turncoat (AI4).  The skill's place for the
        card says at whom the card is aimed and by whom: the seat is asked only after the card is thrown away, and
        has no way out -- so the card is where it is decided."""
        engine = self.table("palkia", ("lord", "rebel", "turncoat", "rebel", "loyalist"))
        view = seat(engine.observation_for("P1"))
        self.assertEqual([(player.player_id, player.identity) for player in view.players][1:], [("AI1", "lord"), ("AI2", "rebel"), ("AI3", "rebel"), ("AI4", "turncoat")])
        self.assertEqual(dict(view.distances_from_viewer), {"P1": 0, "AI1": 1, "AI2": 2, "AI3": 2, "AI4": 1})
        card = lambda aimed, source, hint={"pick": "least", "categories": ["use"], "optional": True, "use": True, "count": 1}: asked(
            "yakong:card", option("pass", "pass"), option("use:card:1", "use", "card:1"), ai=hint, target_id=aimed, source_id=source)
        way_out = ("pass", "no_seat_against_the_computer_to_turn_the_card_on_to")
        # its own 杀 at the turncoat, and the lord the only other seat it may be turned on to: not paid (38 times in 1,200 games it was, and the lord was named)
        self.assertEqual((wild_answer(view, card("AI4", "P1")), wild_answer(view, card("AI4", "AI2"))), (way_out, way_out))
        # the lord is aimed at: the card is paid, and the turncoat takes the 杀
        self.assertEqual((wild_answer(view, card("AI1", "AI2")), _simple_option(view, card("AI1", "AI2"))), (None, ("use:card:1", "skill_hint")))
        self.assertEqual(wild_answer(view, asked("yakong:seat", option("target:AI4", "target", "AI4"))), ("target:AI4", "the_card_goes_on_to_the_seat_against_the_computer"))
        # of two seats it may be turned on to the rebel goes first, the turncoat next (the computer on a −1 马
        # reaches the seat two away as well)
        on_horseback = self.table("palkia", ("lord", "rebel", "turncoat", "rebel", "loyalist"))
        put_equipment(on_horseback, "P1", "chitu")
        riding = seat(on_horseback.observation_for("P1"))
        self.assertEqual(wild_answer(riding, card("AI1", "AI3")), None)
        self.assertEqual(wild_answer(riding, asked("yakong:seat", option("target:AI4", "target", "AI4"), option("target:AI2", "target", "AI2"))),
                         ("target:AI2", "the_card_goes_on_to_the_seat_against_the_computer"))
        # aimed at the lord by the turncoat himself, or without a word of whom it is aimed at: not paid
        self.assertEqual((wild_answer(view, card("AI1", "AI4")), wild_answer(view, card("AI4", "P1", hint={"pick": "least"}))), (way_out, way_out))
        # a rebel between the lord and the turncoat: its fellow rebel is the friend (the far loyalist's 杀 at him goes on to the lord)
        rebel = seat(self.table("palkia", ("lord", "loyalist", "turncoat", "rebel", "rebel")).observation_for("P1"))
        self.assertEqual([(player.player_id, player.identity) for player in rebel.players][1:], [("AI1", "lord"), ("AI2", "rebel"), ("AI3", "loyalist"), ("AI4", "turncoat")])
        # ...and the turncoat is no friend of theirs: the far loyalist's 杀 at him is left to land (the lord beside is not a seat to turn it on TO)
        between = seat(self.table("palkia", ("lord", "turncoat", "rebel", "loyalist", "rebel")).observation_for("P1"))
        self.assertEqual([(player.player_id, player.identity) for player in between.players][1:], [("AI1", "lord"), ("AI2", "loyalist"), ("AI3", "turncoat"), ("AI4", "rebel")])
        self.assertEqual((wild_answer(rebel, card("AI4", "AI3")), wild_answer(between, card("AI4", "AI3"))), (way_out, None))
        self.assertEqual(wild_answer(between, asked("yakong:seat", option("target:AI1", "target", "AI1"))), ("target:AI1", "the_card_goes_on_to_the_seat_against_the_computer"))
        self.assertEqual(wild_answer(between, card("AI4", "AI1")), way_out)            # the lord's 杀 at a friend: nowhere to turn it but itself

    def test_mischiefs_trick_is_the_first_offered_and_the_seat_of_its_duel_one_against_the_computer(self):
        """``duel`` is the word of the place that names whom a 决斗 goes at; on the place of the trick itself it ranks
        nothing, and that place falls through to the first trick offered.  The first version of the day read it as a
        seat's word on both: on the place of the trick nothing was a seat, and the trick whose id came first was taken
        -- 万箭齐发 every time, which names nobody, so the place of the seat was never asked (none in 300 games;
        24 times on the computer of master)."""
        engine = self.table("sableye")
        view = seat(engine.observation_for("P1"), AI1={"hp": 2}, AI4={"hp": 1})      # a friend and the turncoat, both the weaker
        hint = {"pick": "duel", "optional": False}
        tricks = ("duel", "dismantle", "steal", "draw_two", "borrow_sword", "barbarians", "arrows", "peach_garden",
                  "harvest", "fire_attack", "iron_chain")
        kind = asked("ezuo:kind", *(option(item, item) for item in tricks), ai=hint)
        self.assertEqual((_by_hint(view, kind, hint, believes(view)), _simple_option(view, kind)),
                         (None, ("duel", "first_legal_option")))
        target = asked("ezuo:target", option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"),
                       option("target:AI3", "target", "AI3"), option("target:AI4", "target", "AI4"), ai=hint)
        self.assertEqual((_by_hint(view, target, hint, believes(view)), _simple_option(view, target)),
                         ("target:AI2", ("target:AI2", "the_seats_against_it")))


class YakongsQuestionTests(SkillCase):
    """The skill tells the computer's rule for the card's place at whom the 杀 is aimed and by whom (the ``context``
    of that place): the seat is asked only after the card is thrown away, so without it the card cannot be refused
    where the only seat it could be turned on to is the lord (2026-12-29)."""

    SINNOH = ("palkia", "dialga", "caocao", "caocao", "caocao")

    def test_the_place_of_the_card_says_at_whom_the_card_is_aimed_and_by_whom(self):
        engine = self.scene(self.SINNOH)
        given = self.give(engine, "P1", "tao")[0]
        route = Router({"yakong:card": lambda r: take(r, value=given), "yakong:seat": lambda r: take(r, value="AI3")})
        self.fired(engine, "card_targeted", "AI2", route, kind="sha", source="AI2", target="AI1")
        card = next(request for request in route.asked if request.kind == "yakong:card")
        context = dict(card.context)
        self.assertEqual((context.get("target_id"), context.get("source_id")), ("AI1", "AI2"))
        self.assertEqual((context["ai"]["optional"], context["ai"]["pick"], [item.category for item in card.options]),
                         (True, "least", ["pass", "use", "use", "use", "use", "use"]))
        # and nothing else is told of it
        self.assertTrue(all("source_id" not in dict(request.context) for request in route.asked if request.kind != "yakong:card"))


if __name__ == "__main__":
    unittest.main()
