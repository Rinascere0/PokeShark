"""What the computer believes of the identities it cannot see (``engine/ai_beliefs.py``) and how its play follows
from its own identity and from what it believes of the others (``engine/ai_cards.py``, ``ai_skills.py``,
``ai_answers.py``): the identity layer, since #31.

The values here are what a probe printed in these scenes (the module was run with its assertions made soft and what
it printed was copied here).  What is pinned is what each rule does and by how much it moves a value -- never that the
numbers are the best there are: whether the computer plays better is the arena's to say (``tools/ai_arena.py``).

The seats of the five-player scenes: the computer is the lord (P1), AI1 its loyalist, AI2 and AI3 rebels, AI4 the
turncoat; the lord's identity is public, the others' hidden."""
from __future__ import annotations

import unittest
from dataclasses import replace

from pokeshark.engine.ai_cards import (
    A_REBEL_FIRST,
    A_SEAT,
    DECLINED,
    REBEL_BOUNTY,
    THE_REBELS_FIRST,
    _balance,
    _kill_prize,
    card_score,
)
from pokeshark.engine.ai_answers import answer as by_rule
from pokeshark.engine.ai_beliefs import (
    LOYALIST_BAR,
    REBEL_SUSPECT,
    SURELY_AGAINST,
    TURNCOAT_SUSPECT,
    _team_probability,
    infer_public_identities,
    is_against,
    role_priors,
    simple_beliefs,
)
from pokeshark.engine.ai_skills import HEAL, _heal_worth, skill_option, skill_score
from pokeshark.engine.ai_view import judgment_kinds
from pokeshark.engine.observation import PublicActionRecord
from tests.test_ai_answers import FIVE, forced
from tests.test_ai_cards import all_policies, card_of, chosen, five, opened, play, scene, set_players, skill
from tests.test_ai_skills import answer, asked, lent, option, policies, seat, seated
from tests.test_stage2_rules import put_equipment, put_hand

PRIOR = {"loyalist": 0.25, "rebel": 0.5, "turncoat": 0.25}
"""What a hidden seat is before anything was done: one loyalist, two rebels and a turncoat among four."""



def seen(view, actor: str, kind: str, *targets: str):
    """The view with one public action more: ``actor`` did ``kind`` to the seats named."""
    return replace(view, public_actions=(*view.public_actions, PublicActionRecord(view.turn_number, actor, kind, targets)))


def rounded(distribution: dict[str, float]) -> dict[str, float]:
    return {role: round(value, 3) for role, value in distribution.items()}


def the(view, player_id: str):
    return next(player for player in view.players if player.player_id == player_id)


def rebels_gone(view):
    """The view with both rebels fallen, their identities shown: the lord and two hidden seats are left."""
    return replace(view, players=tuple(replace(player, identity="rebel", alive=False) if player.player_id in {"AI2", "AI3"}
                                       else player for player in view.players))


class EvidenceTests(unittest.TestCase):
    """What was done in public says of the seat that did it, by what is believed of the seat it was done to."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.lord = opened(five()).observation_for("P1")

    def test_a_blow_at_the_lord_is_no_loyalist_s_doing_and_a_rebel_s_nine_times_in_ten(self):
        struck = seen(self.lord, "AI3", "sha", "P1")
        after = infer_public_identities(struck)
        self.assertEqual(rounded(after["AI3"]), {"loyalist": 0.003, "rebel": 0.915, "turncoat": 0.082})
        self.assertEqual(simple_beliefs(struck)["AI3"], after["AI3"])
        for name in ("AI1", "AI2", "AI4"):
            self.assertEqual(after[name], PRIOR)
        # every blow the table saw at the lord counts in full
        twice = seen(struck, "AI3", "duel", "P1")
        self.assertEqual(rounded(infer_public_identities(twice)["AI3"]), {"loyalist": 0.0, "rebel": 0.984, "turncoat": 0.016})
        # and whatever else the seat did does not bring the loyalist back
        fellow = seen(seen(twice, "AI2", "sha", "P1"), "AI3", "sha", "AI2")
        self.assertLess(infer_public_identities(fellow)["AI3"]["loyalist"], 0.001)

    def test_the_simple_computer_reads_no_more_than_who_struck_the_lord(self):
        fought = seen(seen(self.lord, "AI3", "sha", "P1"), "AI1", "sha", "AI3")
        self.assertEqual(rounded(infer_public_identities(fought)["AI1"]), {"loyalist": 0.615, "rebel": 0.135, "turncoat": 0.25})
        self.assertEqual(simple_beliefs(fought)["AI1"], PRIOR)

    def test_a_seat_that_fights_one_that_struck_the_lord_is_the_more_likely_a_loyalist_the_first_time_most(self):
        fought = seen(seen(self.lord, "AI3", "sha", "P1"), "AI1", "sha", "AI3")
        once = infer_public_identities(fought)["AI1"]
        self.assertEqual(rounded(once), {"loyalist": 0.615, "rebel": 0.135, "turncoat": 0.25})
        twice = infer_public_identities(seen(fought, "AI1", "duel", "AI3"))["AI1"]
        self.assertEqual(rounded(twice), {"loyalist": 0.751, "rebel": 0.054, "turncoat": 0.195})
        self.assertGreater(twice["loyalist"], once["loyalist"])
        self.assertLess(twice["loyalist"] - once["loyalist"], once["loyalist"] - PRIOR["loyalist"])

    def test_what_was_done_to_a_seat_that_has_shown_nothing_says_nothing_and_the_more_settled_a_seat_the_more_it_says(self):
        self.assertEqual(infer_public_identities(seen(self.lord, "AI1", "sha", "AI2"))["AI1"], PRIOR)
        self.assertEqual(infer_public_identities(seen(self.lord, "AI1", "rende", "AI2"))["AI1"], PRIOR)
        # the same blow at a rebel that struck the lord (its role settled: 0.83) and at a seat that helped the lord
        # once (0.43): the first moves the more, and the other way
        rebel = seen(self.lord, "AI3", "sha", "P1")
        helper = seen(rebel, "AI2", "qingnang", "P1")
        at_rebel = infer_public_identities(seen(rebel, "AI1", "sha", "AI3"))["AI1"]["loyalist"]
        at_helper = infer_public_identities(seen(helper, "AI1", "sha", "AI2"))["AI1"]["loyalist"]
        self.assertEqual((round(at_rebel, 3), round(at_helper, 3)), (0.615, 0.15))

    def test_one_that_helped_the_lord_is_the_more_likely_a_loyalist_whatever_the_skill_and_one_that_helped_a_rebel_a_rebel(self):
        helped = [rounded(infer_public_identities(seen(self.lord, "AI1", kind, "P1"))["AI1"]) for kind in ("qingnang", "rende", "jieyin")]
        self.assertEqual(helped, [{"loyalist": 0.714, "rebel": 0.018, "turncoat": 0.268}] * 3)
        rebel = seen(self.lord, "AI3", "sha", "P1")
        fed = infer_public_identities(seen(rebel, "AI1", "rende", "AI3"))["AI1"]
        self.assertEqual(rounded(fed), {"loyalist": 0.028, "rebel": 0.761, "turncoat": 0.21})

    def test_one_that_struck_a_seat_the_lord_has_reason_to_trust_is_read_against_by_how_much_reason_he_has(self):
        helper = seen(self.lord, "AI2", "qingnang", "P1")
        fought = seen(helper, "AI1", "sha", "AI2")
        once = infer_public_identities(fought)
        self.assertEqual(rounded(once["AI1"]), {"loyalist": 0.15, "rebel": 0.625, "turncoat": 0.225})
        self.assertEqual((is_against(fought, the(fought, "P1"), the(fought, "AI1"), once),
                          round(_team_probability(fought, the(fought, "P1"), the(fought, "AI2"), once), 3)), (False, 0.714))
        # the helper helped twice: the blow at it counts the more
        trusted = seen(seen(helper, "AI2", "qingnang", "P1"), "AI1", "sha", "AI2")
        twice = infer_public_identities(trusted)
        self.assertLess(twice["AI1"]["loyalist"], once["AI1"]["loyalist"])

    def test_once_the_rebels_are_gone_the_one_that_turns_on_the_seat_the_lord_trusts_is_read_against(self):
        """The lord knows the two hidden seats are his loyalist and the turncoat, and not which is which: one that
        helped him twice is trusted (five in six), and the other is read against for striking it -- but not surely
        enough to be hurt for one blow (``WhoMayBeHurtTests``)."""
        end = rebels_gone(self.lord)
        self.assertEqual([infer_public_identities(end)[name] for name in ("AI1", "AI4")], [{"loyalist": 0.5, "turncoat": 0.5}] * 2)
        helped = seen(seen(end, "AI1", "qingnang", "P1"), "AI1", "qingnang", "P1")
        fought = seen(seen(helped, "AI4", "sha", "AI1"), "AI1", "sha", "AI4")
        after = infer_public_identities(fought)
        self.assertEqual([rounded(after[name]) for name in ("AI1", "AI4")],
                         [{"loyalist": 0.836, "turncoat": 0.164}, {"loyalist": 0.295, "turncoat": 0.705}])
        # one of them shown: the other is the turncoat for certain, whatever it did
        shown = set_players(end, AI1={"identity": "loyalist"})
        self.assertEqual(infer_public_identities(seen(shown, "AI4", "tao", "AI4"))["AI4"], {"turncoat": 1.0})

    def test_whatever_hurt_the_lord_is_read_the_same_a_card_or_a_skill_and_a_skill_of_the_wild_kingdom_too(self):
        at_the_lord = {"loyalist": 0.003, "rebel": 0.915, "turncoat": 0.082}
        for kind in ("sha", "duel", "indulgence", "wusheng", "longdan", "serpent_spear", "fanjian",
                     "qixi", "guose", "menggong", "yingxi"):          # the last two harm: skills of the wild kingdom
            with self.subTest(kind=kind):
                self.assertEqual(rounded(infer_public_identities(seen(self.lord, "AI3", kind, "P1"))["AI3"]), at_the_lord)
        # a 过河拆桥 or a 顺手牵羊 on the lord may be his loyalist's doing -- a 乐不思蜀 taken off him -- so it says
        # less of the seat that did it (``_MAY_FREE_THE_LORD``; ``tests/test_ai_roles.py`` has the rule whole)
        for kind in ("dismantle", "steal"):
            with self.subTest(kind=kind):
                self.assertEqual(rounded(infer_public_identities(seen(self.lord, "AI3", kind, "P1"))["AI3"]),
                                 {"loyalist": 0.011, "rebel": 0.87, "turncoat": 0.119})
        # the two that name two seats: the lord as the victim of a borrowed sword, and as either seat of 离间
        for kind, targets in (("borrow_sword", ("AI2", "P1")), ("lijian", ("AI2", "P1")), ("lijian", ("P1", "AI2"))):
            with self.subTest(kind=kind, targets=targets):
                after = infer_public_identities(seen(self.lord, "AI3", kind, *targets))
                self.assertEqual((rounded(after["AI3"]), after["AI2"]), (at_the_lord, PRIOR))

    def test_what_a_seat_does_to_itself_says_nothing_of_it(self):
        """青囊 names the seat it heals, 华佗 himself included: that is no help to a rebel that struck the lord before."""
        struck = seen(self.lord, "AI3", "sha", "P1")
        after = infer_public_identities(struck)["AI3"]
        self.assertEqual(rounded(after), {"loyalist": 0.003, "rebel": 0.915, "turncoat": 0.082})
        self.assertEqual(infer_public_identities(seen(struck, "AI3", "qingnang", "AI3"))["AI3"], after)

    def test_the_lord_s_calls_are_not_evidence(self):
        for kind in ("hujia", "jijiang"):
            with self.subTest(kind=kind):
                self.assertEqual(infer_public_identities(seen(self.lord, "AI1", kind, "P1"))["AI1"], PRIOR)

    def test_nothing_a_seat_whose_identity_is_public_does_changes_what_it_is_and_a_seat_that_fell_shows_what_it_was(self):
        open = opened(five(public=True)).observation_for("P1")
        self.assertEqual(infer_public_identities(seen(seen(open, "AI4", "sha", "P1"), "AI4", "sha", "AI1")), role_priors(open))
        fallen = set_players(self.lord, AI3={"identity": "rebel", "alive": False})
        after = infer_public_identities(seen(fallen, "AI4", "sha", "P1"))
        self.assertEqual((after["AI3"], rounded(after["AI4"]), rounded(after["AI1"])),
                         ({"rebel": 1.0}, {"loyalist": 0.006, "rebel": 0.843, "turncoat": 0.151}, {"loyalist": 0.333, "rebel": 0.333, "turncoat": 0.333}))

    def test_where_no_identity_is_hidden_nothing_is_inferred(self):
        for view in (scene().observation_for("P1"), scene("two_heroes").observation_for("P1")):
            with self.subTest(mode=view.mode_id):
                self.assertEqual(infer_public_identities(seen(view, "AI1", "sha", "P1")), role_priors(view))


class WhoMayBeHurtTests(unittest.TestCase):
    """A seat is hurt only where what was done in public stands against it, and surely."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = opened(five())
        cls.lord = seat(cls.engine.observation_for("P1"))
        cls.loyalist = seat(cls.engine.observation_for("AI1"))
        cls.rebel = seat(cls.engine.observation_for("AI2"))
        cls.turncoat = seat(cls.engine.observation_for("AI4"))

    def against(self, view, target: str, beliefs=None) -> bool:
        return is_against(view, the(view, view.viewer_id), the(view, target), infer_public_identities(view) if beliefs is None else beliefs)

    def test_the_lord_waits_for_what_a_seat_did(self):
        self.assertEqual([self.against(self.lord, name) for name in ("AI1", "AI2", "AI3", "AI4")], [False] * 4)
        struck = seen(self.lord, "AI3", "sha", "P1")
        self.assertEqual(self.against(struck, "AI3"), True)
        self.assertEqual(self.against(seen(self.lord, "AI3", "sha", "AI3"), "AI3"), False)           # its own play names itself
        for kind in ("tao", "draw_two", "hujia_response"):
            self.assertEqual(self.against(seen(self.lord, "AI3", kind, "P1"), "AI3"), False)

    def test_a_rebel_has_a_friend_among_the_hidden_seats_too(self):
        self.assertEqual([self.against(self.rebel, name) for name in ("P1", "AI1", "AI3", "AI4")], [True, False, False, False])
        self.assertEqual(self.against(seen(self.rebel, "AI1", "qingnang", "P1"), "AI1"), True)
        fought = seen(seen(self.rebel, "AI3", "sha", "P1"), "AI1", "sha", "AI3")
        self.assertEqual([self.against(fought, "AI1"), self.against(seen(fought, "AI1", "duel", "AI3"), "AI1")], [True, True])

    def test_the_loyalist_has_no_friend_among_the_hidden_seats_and_hurts_them_all_but_never_the_lord(self):
        self.assertEqual([self.against(self.loyalist, name) for name in ("P1", "AI2", "AI3", "AI4")], [False, True, True, True])

    def test_the_lord_goes_for_a_seat_believed_a_rebel_surely_and_the_loyalist_unless_it_is_known_no_rebel(self):
        """By what the computer is (the user's rules of 2026-12-29 for the identity game): the LORD hurts a hidden seat
        where it is believed a rebel ``REBEL_SUSPECT`` surely -- one that has shown nothing is one rebel in two and is
        left alone until it shows -- and the LOYALIST hurts every hidden seat but the ones known not to be rebels
        (``LOYALIST_BAR``).  A rebel goes on hurting a seat where it is on its side less surely than
        ``SURELY_AGAINST``.  Until 2026-12-29 the lord's side went by that one measure too: the lord struck a seat he
        took for a rebel five times in ten and his own loyalist's chance at four in ten."""
        believed = {"AI1": {"loyalist": 0.15, "rebel": 0.85}}
        self.assertEqual((self.against(self.lord, "AI1", believed), self.against(self.rebel, "AI1", believed)), (True, False))
        for rebel in (SURELY_AGAINST, 0.5, REBEL_SUSPECT - 0.001, REBEL_SUSPECT):
            with self.subTest(lord=True, rebel=rebel):
                self.assertEqual(self.against(self.lord, "AI1", {"AI1": {"loyalist": 1 - rebel, "rebel": rebel}}),
                                 rebel >= REBEL_SUSPECT)
        for rebel in (LOYALIST_BAR - 0.001, LOYALIST_BAR, 0.9):
            with self.subTest(loyalist=True, rebel=rebel):
                self.assertEqual(self.against(self.loyalist, "AI2", {"AI2": {"loyalist": 1 - rebel, "rebel": rebel}}),
                                 rebel >= LOYALIST_BAR)
        self.assertEqual([self.against(self.rebel, "AI1", {"AI1": {"loyalist": 1 - rebel, "rebel": rebel}})
                          for rebel in (0.26, 0.5, 0.15)], [False, False, True])     # a rebel: by SURELY_AGAINST
        # once the rebels are gone a hidden seat is the loyalist or the turncoat: the lord's side goes for it where it
        # is believed the turncoat ``TURNCOAT_SUSPECT`` surely (the loyalist knows him without being told)
        end = rebels_gone(self.lord)
        self.assertEqual([self.against(end, "AI1", {"AI1": {"loyalist": 1 - share, "turncoat": share}})
                          for share in (0.5, TURNCOAT_SUSPECT - 0.001, TURNCOAT_SUSPECT)], [False, False, True])
        for view in (scene().observation_for("P1"), scene("two_heroes").observation_for("P1")):
            self.assertEqual([is_against(view, the(view, "P1"), the(view, "AI1"), role_priors(view)),
                              is_against(view, the(view, "P1"), the(view, "P1"), role_priors(view))], [True, False])

    def test_once_the_rebels_are_gone_the_one_that_turned_on_the_seat_the_lord_trusts_is_struck_and_that_one_left_alone(self):
        end = rebels_gone(self.lord)
        self.assertEqual([self.against(end, name) for name in ("AI1", "AI4")], [False, False])
        helped = seen(seen(end, "AI1", "qingnang", "P1"), "AI1", "qingnang", "P1")
        fought = seen(seen(helped, "AI4", "sha", "AI1"), "AI1", "sha", "AI4")
        # the one that turned on the seat the lord trusts is read the turncoat seven times in ten, and struck
        # (``TURNCOAT_SUSPECT``; until 2026-12-29 both were left alone, for one blow was not SURELY_AGAINST)
        self.assertEqual([self.against(fought, name) for name in ("AI1", "AI4")], [False, True])
        # the turncoat shown: against the lord
        self.assertEqual(self.against(set_players(end, AI4={"identity": "turncoat"}), "AI4"), True)

    def test_what_the_cards_do_with_it(self):
        quiet = seat(self.lord)
        self.assertEqual([card_score(quiet, play("sha", card_of("sha", "hearts"), name)) for name in ("AI1", "AI2", "AI3", "AI4")],
                         [DECLINED] * 4)
        struck = seen(quiet, "AI3", "sha", "P1")
        self.assertGreater(card_score(struck, play("sha", card_of("sha", "hearts"), "AI3")), 0)
        # and so for the rebel: the lord, and a seat that helped him
        rebel = seat(self.engine.observation_for("AI2"))
        red = play("sha", card_of("sha", "hearts"), "P1", by="AI2")
        self.assertGreater(card_score(rebel, red), 0)
        self.assertEqual(card_score(rebel, play("sha", card_of("sha", "hearts"), "AI1", by="AI2")), DECLINED)
        helped = seen(rebel, "AI1", "qingnang", "P1")
        # 9 the more by the identity: the seat that stands by the lord is the rebels' first mark (``THE_LOYALIST_FIRST``)
        self.assertEqual((card_score(helped, play("sha", card_of("sha", "hearts"), "AI1", by="AI2")),
                          card_score(helped, play("sha", card_of("sha", "hearts"), "AI1", by="AI2"), infer_public_identities(helped))), (-10, 80))


    def test_a_seat_whose_identity_is_public_is_read_by_it_however_it_is_believed_and_the_lord_hunts_the_turncoat_once_his_loyalist_fell(self):
        public = opened(five(public=True)).observation_for("P1")
        lord, loyalist = the(public, "P1"), the(public, "AI1")
        rebel_read = {"AI1": {"loyalist": 0.0, "rebel": 1.0}, "P1": {"lord": 1.0}}
        self.assertEqual((is_against(public, lord, loyalist, rebel_read), is_against(public, loyalist, lord, rebel_read)), (False, False))
        # the lord whose loyalist has fallen (none lives, and no hidden seat can be one): the turncoat made out
        # TURNCOAT_SUSPECT surely is his mark with the rebels -- a seat four tenths a rebel and six the turncoat is
        # struck, one four tenths the turncoat is not (until 2026-12-29 he waited for a rebel suspect that never came)
        fallen = set_players(self.lord, AI3={"identity": "loyalist", "alive": False})
        self.assertEqual([self.against(fallen, "AI1", {"AI1": {"loyalist": 0.0, "rebel": 1 - share, "turncoat": share}})
                          for share in (0.2, TURNCOAT_SUSPECT - 0.001, TURNCOAT_SUSPECT)], [True, False, True])
        # ...the lord's rule only: a loyalist (his loyalist is himself) goes for a rebel and waits for the rest
        own = seat(self.engine.observation_for("AI1"))
        self.assertEqual([is_against(own, the(own, "AI1"), the(own, "AI2"), {"AI2": {"rebel": share, "turncoat": 1 - share}})
                          for share in (LOYALIST_BAR - 0.001, LOYALIST_BAR)], [False, True])

class TurncoatTests(unittest.TestCase):
    """A turncoat is on nobody's side; the lord it is neither for nor against while anyone else lives."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = opened(five("guojia"))
        cls.turncoat = seat(cls.engine.observation_for("AI4"))
        cls.peach = put_hand(cls.engine, "AI4", "tao")
        cls.flash = put_hand(cls.engine, "AI4", "shan")

    def side(self, target: str, view=None) -> float:
        view = view or self.turncoat
        return _team_probability(view, the(view, "AI4"), the(view, target), infer_public_identities(view))

    def test_the_lord_is_half_on_its_side_while_anyone_else_lives_and_against_it_once_they_are_alone(self):
        self.assertEqual([self.side(name) for name in ("P1", "AI1", "AI2", "AI3", "AI4")], [0.5, 0.0, 0.0, 0.0, 1.0])
        alone = set_players(self.turncoat, AI1={"alive": False}, AI2={"alive": False}, AI3={"alive": False})
        self.assertEqual([self.side(name, alone) for name in ("P1", "AI1")], [0.0, 0.0])
        one_left = set_players(self.turncoat, AI1={"alive": False}, AI3={"alive": False})
        self.assertEqual(self.side("P1", one_left), 0.5)

    def dying(self, target: str) -> object:
        return asked("rescue", option("pass", "pass"), option(f"peach:{self.peach}", "peach", self.peach), target_id=target)

    def test_it_spends_no_card_on_the_lord_but_a_peach_when_he_is_dying_with_others_still_alive(self):
        saved = (f"peach:{self.peach}", "a_peach_for_the_lord_it_cannot_win_without")
        self.assertEqual(answer(self.turncoat, self.dying("P1")), saved)
        for name, policy in policies("guojia").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(self.turncoat, self.dying("P1"), policy), saved)
        alone = set_players(self.turncoat, AI1={"alive": False}, AI2={"alive": False}, AI3={"alive": False})
        self.assertEqual(answer(alone, self.dying("P1")), ("pass", "the_dying_seat_is_not_on_the_computer_s_side"))
        # what 急救 lends goes for the lord too
        red = put_hand(self.engine, "AI4", "sha", suit="hearts")
        lent_peach = asked("rescue", option("pass", "pass"), option(f"jijiu:{red}", "peach", red), target_id="P1")
        self.assertEqual(answer(self.engine.observation_for("AI4"), lent_peach),
                         (f"jijiu:{red}", "a_card_lent_as_a_peach_for_the_lord_it_cannot_win_without"))
        for other in ("AI1", "AI2", "AI3"):
            self.assertEqual(answer(self.turncoat, self.dying(other)), ("pass", "the_dying_seat_is_not_on_the_computer_s_side"))
        call = asked("hujia", option("pass", "pass"), option(f"flash:{self.flash}", "flash", self.flash), target_id="P1")
        self.assertEqual(answer(self.turncoat, call), ("pass", "the_lord_is_not_on_the_computer_s_side"))
        trick = asked("nullification", option("pass", "pass"), option(f"negate:{self.flash}", "negate", self.flash),
                      target_id="P1", trick_kind_id="duel", cancelled=False, trick_card_id=None)
        self.assertEqual(answer(self.turncoat, trick), ("pass", "what_the_trick_does_there_is_not_worth_a_negate"))

    def test_it_neither_takes_from_the_lord_nor_frees_him_of_a_delayed_trick(self):
        view = seat(self.turncoat)
        self.assertEqual([card_score(view, play(kind, card_of(kind), "P1", by="AI4")) for kind in ("sha", "duel", "dismantle", "steal", "indulgence")],
                         [DECLINED] * 5)
        self.assertEqual(card_score(view, play("borrow_sword", card_of("borrow_sword"), "P1", "AI2", by="AI4")), DECLINED)
        indulged = set_players(view, P1={"judgment_card_ids": (card_of("indulgence"),)})
        self.assertEqual(judgment_kinds(the(indulged, "P1")), {"indulgence"})
        self.assertEqual((card_score(indulged, play("dismantle", card_of("dismantle"), "P1", by="AI4")),
                          card_score(indulged, play("steal", card_of("steal"), "P1", by="AI4"))), (DECLINED, DECLINED))

    def test_it_goes_for_the_side_that_has_the_more_strength_and_never_for_the_lord_while_another_lives(self):
        """内奸: whichever side has the more strength is the one it hurts (the user's rule of 2026-12-29: 主+忠 >= 反，
        先攻击忠，否则攻击反; ``turncoat_hunts``); the lord never while anybody else lives.  In this scene the lord has
        nothing in his hand, so his side is the weaker and the turncoat goes for the rebels.  Until 2026-12-29 the
        worth of a seat rose with how surely it was a rebel, whatever the table's strength, and the turncoat struck at
        the rebels and at the lord's side alike from its first turn."""
        view = seat(self.turncoat)
        beliefs = {"P1": {"lord": 1.0}, "AI1": {"loyalist": 1.0}, "AI2": {"rebel": 1.0}, "AI3": {"rebel": 1.0}, "AI4": {"turncoat": 1.0}}
        self.assertEqual([_balance(view, the(view, "AI4"), the(view, name), beliefs) for name in ("AI2", "AI3", "AI1")],
                         [A_REBEL_FIRST, A_REBEL_FIRST, -A_REBEL_FIRST])
        # a seat that may be either is of the side it is at least half surely of
        self.assertEqual([_balance(view, the(view, "AI4"), the(view, "AI1"), {**beliefs, "AI1": {"loyalist": share, "rebel": 1 - share}})
                          for share in (0.6, 0.5, 0.4)], [-A_REBEL_FIRST, A_REBEL_FIRST, A_REBEL_FIRST])
        red = lambda target: play("sha", card_of("sha", "hearts"), target, by="AI4")
        # in the worth of its cards: a rebel; the loyalist and the lord are left alone
        self.assertEqual([card_score(view, red(name), beliefs) for name in ("AI2", "AI1", "P1")], [72, DECLINED, DECLINED])
        # the lord's side the stronger (the lord with four cards): the loyalist, and the rebels are left alone
        strong = set_players(view, P1={"hand_count": 4})
        self.assertEqual([card_score(strong, red(name), beliefs) for name in ("AI2", "AI1", "P1")], [DECLINED, 72, DECLINED])
        # alone with the lord
        alone = set_players(view, AI1={"alive": False}, AI2={"alive": False}, AI3={"alive": False})
        self.assertGreater(card_score(alone, red("P1"), beliefs), 0)
        # a rebel's death brings three cards: the last vigour of a rebel is worth 18 the more, the loyalist's no more
        weak_lord = set_players(view, P1={"hp": 1, "hand_count": 0}, AI1={"hp": 1, "hand_count": 0})
        weak_rebels = set_players(view, AI2={"hp": 1, "hand_count": 0}, AI3={"hp": 1, "hand_count": 0})
        for name, scene in (("AI2", weak_lord), ("AI1", weak_rebels)):      # the rebels the stronger, the lord's side the stronger
            with self.subTest(target=name):
                last = set_players(scene, **{name: {"hp": 1, "hand_count": 0}})
                at_two = card_score(set_players(scene, **{name: {"hp": 2, "hand_count": 0}}), red(name), beliefs)
                self.assertEqual(card_score(last, red(name), beliefs) - at_two, 38 if name == "AI2" else 20)     # three cards for the rebel


class TheLordsSideTests(unittest.TestCase):
    """The lord's side goes for the rebels first and weighs what a death costs and brings."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = opened(five())
        cls.lord = seat(cls.engine.observation_for("P1"))

    def test_what_a_card_is_worth_is_weighed_by_how_surely_the_seat_is_against_the_computer(self):
        sure = {"AI1": {"loyalist": 0.0, "rebel": 1.0}}
        half = {"AI1": {"loyalist": 0.1, "rebel": 0.9}}
        for kind in ("sha", "duel", "dismantle", "steal", "indulgence"):
            with self.subTest(kind=kind):
                card = play(kind, card_of(kind), "AI1")
                self.assertEqual((card_score(self.lord, card, sure), card_score(self.lord, card, half)),
                                 {"sha": (72, 65), "duel": (13, 12), "dismantle": (50, 45), "steal": (60, 54), "indulgence": (71, 64)}[kind])
        # the lord strikes a seat believed a rebel REBEL_SUSPECT surely, and no other
        self.assertEqual([card_score(self.lord, play("sha", card_of("sha", "hearts"), "AI1"), {"AI1": {"loyalist": 0.15, "rebel": 0.85}}),
                          card_score(self.lord, play("sha", card_of("sha", "hearts"), "AI1"), {"AI1": {"loyalist": 0.3, "rebel": 0.7}})],
                         [61, DECLINED])

    def test_what_the_identity_adds_to_a_duel_counts_by_the_chance_the_duel_is_won(self):
        # the rebel's computer: the lord and a seat surely the loyalist, the same in vigour and in cards.  Where the
        # rebels rush the lord (nothing made out of the loyalist: ``rushes_the_lord``) a blow at him is worth 25 over
        # one at a loyalist (``_goes_first``: the rebels win when he falls) -- in a duel only by the chance the duel is
        # won: a quarter of it with no 杀 in the hand, two thirds with one, all but with four; 曹操's 奸雄 takes 3 off
        # each wound of the lord; and a loyalist nothing is known of is not struck at all (one rebel in two)
        rebel = set_players(seat(self.engine.observation_for("AI2")), P1={"hp": 4, "max_hp": 4, "hand_count": 4})
        beliefs = {"P1": {"lord": 1.0}, "AI1": {"loyalist": 1.0}, "AI2": {"rebel": 1.0}}
        unknown = {**beliefs, "AI1": {"loyalist": 0.25, "rebel": 0.5, "turncoat": 0.25}}

        def duels_with(believed):
            duels = []
            for kills in (0, 1, 2, 4):
                hand = (card_of("sha"),) * kills + (card_of("shan"),) * (4 - kills)
                mine = set_players(rebel, AI2={"own_hand_card_ids": hand, "hand_count": 4})
                duels.append(tuple(card_score(mine, play("duel", card_of("duel"), target, by="AI2"), believed) for target in ("P1", "AI1")))
            return duels

        rushing = duels_with(unknown)
        self.assertEqual(rushing, [(26, DECLINED), (84, DECLINED), (118, DECLINED), (128, DECLINED)])
        # the loyalist made out (since 2026-12-29, the user's rule: 反贼根据场况优先攻击主公或忠臣): the rebels take him
        # out first -- 12 over the lord (``THE_LOYALIST_FIRST``), in a duel by the chance it is won: a quarter, two
        # thirds, all but, all
        duels = duels_with(beliefs)
        self.assertEqual(duels, [(19, 25), (67, 78), (95, 109), (103, 118)])
        self.assertEqual([at_loyalist - at_lord for at_lord, at_loyalist in duels], [6, 11, 14, 15])

    def test_a_rebel_is_worth_the_more_by_how_surely_it_is_one_to_the_lord_and_to_the_loyalist_only(self):
        red = play("sha", card_of("sha", "hearts"), "AI1")
        rebel = {"AI1": {"loyalist": 0.1, "rebel": 0.9}}
        doubtful = {"AI1": {"loyalist": 0.1, "rebel": 0.5, "turncoat": 0.4}}
        # the lord strikes the one and not the other (``REBEL_SUSPECT``); the loyalist both, the more surely a rebel
        # the more (``LOYALIST_BAR``)
        self.assertEqual((card_score(self.lord, red, rebel), card_score(self.lord, red, doubtful)), (65, DECLINED))
        loyalist = seat(self.engine.observation_for("AI1"))
        kill = play("sha", card_of("sha", "hearts"), "AI2", by="AI1")
        self.assertEqual(card_score(loyalist, kill, {"AI2": {"rebel": 1.0}}) - card_score(loyalist, kill, {"AI2": {"rebel": 0.5, "turncoat": 0.5}}),
                         round(THE_REBELS_FIRST) - round(THE_REBELS_FIRST * 0.5))
        # and nothing of it to a rebel or a turncoat: to them the two seats are worth the same
        for viewer, own in (("AI2", "rebel"), ("AI4", "turncoat")):
            with self.subTest(viewer=viewer):
                view = seat(self.engine.observation_for(viewer))
                card = play("sha", card_of("sha", "hearts"), "AI1", by=viewer)
                self.assertEqual(card_score(view, card, {**rebel, viewer: {own: 1.0}}), card_score(view, card, {**doubtful, viewer: {own: 1.0}}))

    def test_a_rebel_s_death_is_worth_three_cards_to_whoever_causes_it(self):
        sure, half = {"loyalist": 0.0, "rebel": 1.0}, {"loyalist": 0.5, "rebel": 0.5}
        for viewer, target in (("P1", "AI1"), ("AI1", "AI2"), ("AI4", "AI1")):
            with self.subTest(viewer=viewer):
                view = set_players(seat(self.engine.observation_for(viewer)), **{target: {"hp": 1, "hand_count": 0}})
                own = the(view, viewer)
                beliefs = lambda believed: {target: believed, viewer: {own.identity: 1.0}}
                self.assertEqual(_kill_prize(view, own, the(view, target), beliefs(sure), 0.0), REBEL_BOUNTY)
                self.assertEqual(_kill_prize(view, own, the(view, target), beliefs(half), 0.5), -6)
                # in the worth of the 杀 that would take the last vigour, over one that would not
                card = play("sha", card_of("sha", "hearts"), target, by=viewer)
                last = card_score(view, card, beliefs(sure))
                not_last = card_score(set_players(view, **{target: {"hp": 2}}), card, beliefs(sure))
                self.assertEqual((last, last - not_last), (137, 38))

    def test_the_lord_who_causes_a_loyalist_s_death_loses_what_it_holds_and_knows_it(self):
        engine, (shan, tao) = opened(seated("caocao", [("shan", None), ("tao", None)], mode="five_player_identity", public=False))
        put_equipment(engine, "P1", "bagua_formation")
        view = set_players(seat(engine.observation_for("P1")), AI1={"hp": 1, "hand_count": 0})
        lord, loyalist = the(view, "P1"), the(view, "AI1")
        held = 9 + 10 + 30                                       # a 闪, a 桃 and the armour it wears
        self.assertEqual(_kill_prize(view, lord, loyalist, {"AI1": {"loyalist": 1.0}}, 1.0), -(A_SEAT + held))
        half = {"loyalist": 0.5, "rebel": 0.5}
        self.assertEqual(_kill_prize(view, lord, loyalist, {"AI1": half}, 0.5), round(REBEL_BOUNTY * 0.5) - round((A_SEAT + held) * 0.5))
        # nine in ten a rebel (struck, ``REBEL_SUSPECT``) and one in ten his loyalist: the last vigour is worth 22 less
        # to the lord than where the seat is no loyalist
        red = play("sha", card_of("sha", "hearts"), "AI1")
        at_one, at_two = {"AI1": {"loyalist": 0.1, "rebel": 0.9}}, {"AI1": {"loyalist": 0.0, "rebel": 1.0}}
        self.assertEqual(card_score(view, red, at_one) - card_score(view, red, at_two), -22)
        # the same death costs the loyalist that causes it no cards
        other = set_players(seat(engine.observation_for("AI1")), AI2={"hp": 1, "hand_count": 0})
        self.assertEqual(_kill_prize(other, the(other, "AI1"), the(other, "AI2"), {"AI2": {"loyalist": 0.2, "rebel": 0.8}}, 0.2),
                         round(REBEL_BOUNTY * 0.8) - round(A_SEAT * 0.2))

    def test_what_the_lord_s_last_blow_bring_and_cost_him_by_what_the_seat_may_be(self):
        engine, (_shan, _tao) = opened(seated("caocao", [("shan", None), ("tao", None)], mode="five_player_identity", public=False))
        put_equipment(engine, "P1", "bagua_formation")
        view = set_players(seat(engine.observation_for("P1")), AI1={"hp": 1, "hand_count": 0})
        lord, loyalist = the(view, "P1"), the(view, "AI1")
        red = play("sha", card_of("sha", "hearts"), "AI1")
        third = {"loyalist": 0.1, "rebel": 0.8, "turncoat": 0.1}
        self.assertEqual(_kill_prize(view, lord, loyalist, {"AI1": third}, 0.1), 6)      # eight in ten a rebel, a tenth a loyalist
        self.assertEqual((card_score(view, red, {"AI1": third}), card_score(set_players(view, AI1={"hp": 2}), red, {"AI1": third})), (112, 88))
        # a seat six tenths a rebel is not struck by the lord while a rebel lives (``REBEL_SUSPECT``), whatever the prize
        six = {"loyalist": 0.1, "rebel": 0.6, "turncoat": 0.3}
        self.assertEqual((_kill_prize(view, lord, loyalist, {"AI1": six}, 0.1), card_score(view, red, {"AI1": six})), (3, DECLINED))
        half = {"loyalist": 0.0, "rebel": 0.5, "turncoat": 0.5}
        self.assertEqual(_kill_prize(view, lord, loyalist, {"AI1": half}, 0.0), 9)       # half a rebel: half of what his death brings
        self.assertEqual(card_score(view, red, {"AI1": {"loyalist": 0.2, "rebel": 0.2, "turncoat": 0.6}}), DECLINED)

    def test_a_duel_at_the_last_vigour_carries_the_prize_of_the_kill(self):
        sure = {"AI1": {"loyalist": 0.0, "rebel": 1.0}}
        duel = play("duel", card_of("duel"), "AI1")
        self.assertEqual((card_score(self.lord, duel, sure), card_score(set_players(self.lord, AI1={"hp": 1}), duel, sure)), (13, 63))
        rebel, beliefs = seat(self.engine.observation_for("AI2")), {"P1": {"lord": 1.0}, "AI1": {"loyalist": 1.0}, "AI2": {"rebel": 1.0}}
        at = lambda hp: card_score(set_players(rebel, AI1={"hp": hp}), play("duel", card_of("duel"), "AI1", by="AI2"), beliefs)
        self.assertEqual((at(4), at(1)), (25, 57))           # a rebel's duel at the loyalist: 3 for who he is, a seat's death and no bounty

    def test_fanjian_at_the_last_vigour_carries_the_prize_of_the_kill(self):
        engine, _ = opened(seated("zhouyu", [], mode="five_player_identity"))
        view = seat(engine.observation_for("P1"))
        fanjian, sure = lent("fanjian", "AI2"), {"AI2": {"loyalist": 0.0, "rebel": 1.0}}
        self.assertEqual((skill_score(view, fanjian), skill_score(set_players(view, AI2={"hp": 1}), fanjian)), (31, 68))
        doubted = {"AI2": {"loyalist": 0.1, "rebel": 0.9}}
        self.assertEqual((skill_score(view, fanjian, doubted), skill_score(set_players(view, AI2={"hp": 1}), fanjian, doubted)), (27, 59))

    def test_no_vigour_is_brought_back_to_a_seat_believed_half_on_each_side(self):
        wounded = set_players(self.lord, AI1={"hp": 2})
        self.assertEqual(_heal_worth(wounded, the(wounded, "P1"), the(wounded, "AI1"), {"AI1": {"loyalist": 0.5, "rebel": 0.5}}), 0.0)
        self.assertEqual(_heal_worth(wounded, the(wounded, "P1"), the(wounded, "AI1"), {"AI1": {"loyalist": 1.0}}), HEAL + 12)

    def test_the_lord_calls_for_a_kill_only_at_a_seat_it_may_hurt(self):
        liubei = opened(five("liubei"))
        call, view = skill("jijiang", "AI2"), liubei.observation_for("P1")
        self.assertEqual((skill_score(view, call, role_priors(view)), skill_score(seen(view, "AI2", "sha", "P1"), call, None)), (-10, 74))


class HiddenSeatsInThePromptsTests(unittest.TestCase):
    """The rules that ask for a seat -- 突袭, 流离, 方天画戟, the follow-up of 青龙偃月刀 -- go by ``is_against`` as the
    cards do: a hidden seat believed half and half is left out as surely as a loyalist would be, and one believed
    against is taken.  The computer is the LORD here, so a seat is against it where it is believed a rebel
    ``REBEL_SUSPECT`` surely (since 2026-12-29; before, the lord's side asked only that the seat be on it less surely
    than ``SURELY_AGAINST``, and left a seat believed a rebel eight times in ten alone).  Until #31 these rules asked only
    that the seat be not more on the computer's side than against it."""

    def test_tuxi_takes_from_a_hidden_seat_believed_against_and_from_none_believed_half(self):
        engine, _ = opened(seated("zhangliao", [], mode="five_player_identity", public=False))
        view = seat(engine.observation_for("P1"))
        beliefs = lambda loyal: {**role_priors(view), "AI2": {"loyalist": loyal, "rebel": 1 - loyal}, "AI3": {"loyalist": 0.5, "rebel": 0.5}}
        trigger = asked("tuxi", option("yes", "yes"), option("pass", "pass"))
        self.assertEqual([skill_option(view, trigger, beliefs(loyal))[0] for loyal in (0.5, 0.3, 0.1)], ["pass", "pass", "yes"])
        targets = asked("tuxi_targets", *(option(f"target:{who}", "target", who) for who in ("AI1", "AI2", "AI3", "AI4")), most=2)
        held = {who: {"hand_count": count} for who, count in (("AI1", 0), ("AI2", 3), ("AI3", 5), ("AI4", 0))}
        self.assertEqual([skill_option(seat(view, **held), targets, beliefs(loyal)) for loyal in (0.5, 0.3, 0.1)],
                         [None, None, ("target:AI2", "the_seats_against_it_that_hold_the_most")])     # None: no seat against, so no rule of its own

    def test_liuli_sends_the_kill_on_to_a_seat_believed_against_and_never_to_one_believed_half(self):
        engine, ids = opened(seated("daqiao", [("borrow_sword", None), ("shan", None)], mode="five_player_identity",
                                    roles=("lord", "rebel", "rebel", "loyalist", "loyalist"), public=False))
        ids.append(put_equipment(engine, "P1", "qinggang_sword"))          # reach two: the next seat and the one after it
        view = seat(engine.observation_for("P1"))
        send = asked("liuli", option("pass", "pass"), *(option(f"discard:{card}", "discard", card) for card in ids),
                     source_id="AI1", original_target_id="P1")
        targets = asked("liuli_target", *(option(f"target:{who}", "target", who) for who in ("AI2", "AI3", "AI4")), source_id="AI1")
        half, against = {"loyalist": 0.5, "rebel": 0.5}, {"loyalist": 0.1, "rebel": 0.9}
        beliefs = lambda **seats: {**role_priors(view), **seats}
        self.assertEqual(skill_option(view, send, beliefs(AI2=half)), ("pass", "no_seat_against_the_computer_is_in_reach"))
        self.assertEqual(skill_option(view, send, beliefs(AI2=against)), (f"discard:{ids[0]}", "the_kill_goes_on_to_a_seat_against_the_computer"))
        # which: one believed against before one believed half, though that one is the easier to hurt
        easier = set_players(view, AI2={"hp": 4, "max_hp": 4, "hand_count": 0})
        named = "the_seat_against_the_computer_that_is_easiest_to_hurt"
        self.assertEqual((skill_option(easier, targets, beliefs(AI2=half, AI3=against)), skill_option(view, targets, beliefs(AI2=against, AI3=half))),
                         (("target:AI3", named), ("target:AI2", named)))
        # of those believed against the easier to hurt comes first, not the more surely against
        near_dying = set_players(view, AI3={"hp": 1, "max_hp": 4, "hand_count": 0})
        self.assertEqual(skill_option(near_dying, targets, beliefs(AI2={"loyalist": 0.0, "rebel": 1.0}, AI3={"loyalist": 0.1, "rebel": 0.9})),
                         ("target:AI3", named))
        # where the engine offers no seat against (what is legal is decided by the card thrown away, which the view
        # does not retrace): the one least on the computer's side -- a hidden seat at the prior before the lord, the
        # lord with nothing in hand too (until 2026-12-29 the easier to hurt came first, and the lord was named)
        engine, ids = opened(seated("daqiao", [("borrow_sword", None), ("shan", None)], mode="five_player_identity",
                                    roles=("lord", "loyalist", "rebel", "rebel", "loyalist"), public=False))
        put_equipment(engine, "P1", "qinggang_sword")
        loyal = set_players(seat(engine.observation_for("AI4")), AI3={"alive": False, "identity": "rebel"})
        only_friends = asked("liuli_target", option("target:P1", "target", "P1"), option("target:AI1", "target", "AI1"), source_id="AI2")
        self.assertEqual((skill_option(loyal, only_friends, None), skill_option(set_players(loyal, P1={"hand_count": 0}), only_friends, None)),
                         (("target:AI1", named), ("target:AI1", named)))
        # the lord with his loyalist and the turncoat to choose from: the turncoat is nobody's, and takes the 杀
        lord = opened(seated("daqiao", [("shan", None)], mode="five_player_identity")[0]).observation_for("P1")
        either = asked("liuli_target", option("target:AI1", "target", "AI1"), option("target:AI4", "target", "AI4"), source_id="AI2")
        self.assertEqual((skill_option(lord, either, None), skill_option(set_players(lord, AI1={"hand_count": 0}), either, None)),
                         (("target:AI4", named), ("target:AI4", named)))

    def test_the_blade_goes_on_at_a_hidden_seat_believed_against_and_not_at_one_believed_half(self):
        engine, (_tao, _flash, _kill, other) = opened(seated(
            "zhangfei", [("tao", None), ("shan", None), ("sha", None), ("sha", None)], mode="five_player_identity", roles=FIVE,
            public=False))
        blade = asked("qinglong_followup", option("stop", "pass"), option(f"continue:{other}", "continue", other))
        aimed = forced(engine.observation_for("P1"), "AI2", "AI3")           # a borrowed sword makes the computer 杀 AI2
        beliefs = lambda believed: {**role_priors(aimed), "AI2": believed}
        left = ("stop", "the_seat_is_on_the_computer_s_side")
        self.assertEqual([by_rule(aimed, blade, beliefs(believed)) for believed in (PRIOR, {"loyalist": 0.5, "rebel": 0.5}, {"loyalist": 0.3, "rebel": 0.7})],
                         [left] * 3)
        self.assertEqual(by_rule(aimed, blade, beliefs({"loyalist": 0.1, "rebel": 0.9})), (f"continue:{other}", "the_kill_worth_the_least_kept"))

    def test_the_halberd_adds_a_hidden_seat_believed_against_and_never_one_believed_half(self):
        view = seat(opened(five("sunquan", FIVE, public=False)).observation_for("P1"))
        request = asked("halberd_targets", option("target:AI3", "target", "AI3"), option("target:AI1", "target", "AI1"),
                        option("target:AI2", "target", "AI2"), option("target:AI4", "target", "AI4"), most=2)
        beliefs = lambda **seats: {**role_priors(view), **seats}
        added = "the_seats_against_the_computer_that_are_easiest_to_hurt"
        self.assertEqual(by_rule(view, request, beliefs()), ((), "no_seat_against_the_computer_to_add"))
        self.assertEqual(by_rule(view, request, beliefs(AI2={"loyalist": 0.5, "rebel": 0.5}, AI3={"loyalist": 0.1, "rebel": 0.9})), ("target:AI3", added))
        # both believed rebels more surely than REBEL_SUSPECT: both are added, the easier to hurt first
        self.assertEqual(by_rule(view, request, beliefs(AI2={"loyalist": 0.2, "rebel": 0.8}, AI3={"loyalist": 0.1, "rebel": 0.9})),
                         (("target:AI2", "target:AI3"), added))


class RebelTests(unittest.TestCase):
    """The rebels win when the lord falls: their cards are worth more at him, his last vigour most."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.rebel = seat(opened(five()).observation_for("AI2"))

    def test_the_lord_s_last_vigour_is_the_game(self):
        red, beliefs = play("sha", card_of("sha", "hearts"), "P1", by="AI2"), {"P1": {"lord": 1.0}, "AI2": {"rebel": 1.0}}
        at_two = card_score(set_players(self.rebel, P1={"hp": 2}), red, beliefs)
        at_one = card_score(set_players(self.rebel, P1={"hp": 1}), red, beliefs)
        self.assertEqual((at_two, at_one - at_two), (127, 64))          # 50 for the game (THE_GAME) and 14 for the seat's last vigour
        # where the seat is no lord the last vigour is worth only what any seat's last vigour is
        other = play("sha", card_of("sha", "hearts"), "AI1", by="AI2")
        enemy = {"AI1": {"loyalist": 1.0}, "AI2": {"rebel": 1.0}}
        self.assertEqual(card_score(set_players(self.rebel, AI1={"hp": 1}), other, enemy)
                         - card_score(set_players(self.rebel, AI1={"hp": 2}), other, enemy), 20)          # 14 for the last vigour and 6 more of the seat

    def test_a_seat_that_may_be_a_fellow_rebel_is_not_finished_off(self):
        last = set_players(self.rebel, AI3={"hp": 1, "hand_count": 0})
        might = {"AI3": {"rebel": 0.3, "turncoat": 0.7}, "AI2": {"rebel": 1.0}}
        self.assertEqual(_kill_prize(self.rebel, the(self.rebel, "AI2"), the(last, "AI3"), might, 0.3), -round(A_SEAT * 0.3))


class PlayTests(unittest.TestCase):
    """What the computer does with it, every way it is made."""

    def test_every_difficulty_leaves_a_seat_that_has_shown_nothing_alone_and_fights_one_that_struck_the_lord(self):
        view = seat(opened(five("caocao")).observation_for("P1"))
        red = play("sha", card_of("sha", "hearts"), "AI3")
        for name, policy in all_policies().items():
            with self.subTest(policy=name):
                self.assertIsNone(chosen(policy, view, (red,))[0])
                self.assertEqual(chosen(policy, seen(view, "AI3", "sha", "P1"), (red,))[0], red.action_id)
