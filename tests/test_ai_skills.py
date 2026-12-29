"""What the skills of the standard heroes are worth to the computer (``engine/ai_skills.py``) and how it answers their
questions.

The values here are what a probe printed in these scenes (the probe is not a test run: the module was run with its
assertions made soft and what it printed was copied here).  What is pinned is that each rule moves the value the way it
says and by how much, and what each difficulty does with it -- never that the numbers are the best there are: whether the
computer plays better is the arena's to say (``tools/ai_arena.py``)."""
from __future__ import annotations

import unittest
from dataclasses import replace
from unittest import mock

from pokeshark.data.cards import CARD_BY_ID
from pokeshark.data.modes import Difficulty
from pokeshark.engine import ai_skills
from pokeshark.engine.actions import ActionIntent, ChoiceOption, DecisionRequest, GameAction
from pokeshark.engine.ai import (
    SimpleAI, StrategicAI, _personality_adjustment, _scored, _simple_option, make_personality_profile,
)
from pokeshark.engine.ai_cards import _by_own_skills, card_score
from pokeshark.engine.ai_beliefs import infer_public_identities, role_priors
from pokeshark.engine.ai_cards import DECLINED, NEVER
from pokeshark.engine.ai_skills import kept_here, lent_answer, skill_option, skill_score
from pokeshark.engine.observation import ObservedPlayer
from tests.test_ai_cards import believes, card_of, equip, five, play, scene, set_players
from tests.test_stage2_rules import put_equipment, put_hand

ROLES = ("lord", "loyalist", "rebel", "rebel", "turncoat")
"""The identities of the five seats in the scenes: the computer's, then a loyalist, two rebels and a turncoat."""


# ---- scenes, actions and questions -------------------------------------------------------------------------------


def seated(hero: str, cards=(), *, mode: str = "duel", roles: tuple[str, ...] = ROLES, public: bool = True):
    """A game of ``mode`` with ``hero`` at the first seat, ``cards`` -- ``(kind, suit or None)`` -- in its hand and no
    others; the engine, and the ids of those cards in their order.  In five players the seats have ``roles``."""
    if mode == "five_player_identity":
        engine = five(hero, roles, public)
    else:
        engine = scene(mode, hero)
    return engine, [put_hand(engine, "P1", kind, suit=suit) for kind, suit in cards]


def lent(skill_id: str, *targets: str, cards=(), choice: str | None = None) -> GameAction:
    """A skill's action as the engine offers it in the play phase: what it spends in ``cost_card_ids``."""
    action_id = ":".join(["skill", "kill" if skill_id == "wusheng" else skill_id,
                          *(card for item in cards for card in (item,)), *targets])
    return GameAction(action_id, skill_id,
                      ActionIntent("P1", skill_id=skill_id, cost_card_ids=tuple(cards), choice=choice, target_ids=targets))


def asked(kind: str, *options: ChoiceOption, least: int = 1, most: int = 1, **context) -> DecisionRequest:
    return DecisionRequest(kind, "P1", kind, "", options, least, most, tuple(context.items()))


def option(choice_id: str, category: str, value=None) -> ChoiceOption:
    return ChoiceOption(choice_id, choice_id, category, value if value is not None else choice_id.split(":", 1)[-1])


def seat(view, **by_id):
    """The view with some of its seats changed, every seat at four vigour with four cards in the hand unless said."""
    players = []
    for player in view.players:
        if player.player_id == "P1":
            players.append(player)
        else:
            players.append(replace(player, hp=4, max_hp=4, hand_count=4))
    return set_players(replace(view, players=tuple(players)), **by_id)


def answer(view, request: DecisionRequest, policy=None):
    """What is answered to ``request`` on ``view`` -- by the rule of every difficulty (``_simple_option``) or by the
    policy given: ``(choice, reason)`` or None where there is no rule of the skills' own."""
    if policy is None:
        return _simple_option(view, request)
    policy.choose_option(view, request)
    trace = policy.option_decisions[-1]
    return trace.choice_ids[0] if len(trace.choice_ids) == 1 else trace.choice_ids, trace.reason


def hero(view, who: str, hero_id: str):
    """The view with the seat ``who`` as another hero, with that hero's skills."""
    from pokeshark.data.heroes import HERO_BY_ID
    return set_players(view, **{who: {"hero_id": hero_id, "skills": tuple(s.rsplit(".", 1)[-1] for s in HERO_BY_ID[hero_id].skill_ids)}})


def policies(hero: str) -> dict[str, object]:
    """The computer of every way it is made, for a hero of the standard pool."""
    return {"baseline": SimpleAI(), **{level.value: StrategicAI(difficulty=level, personality=make_personality_profile(hero, 3))
                                      for level in (Difficulty.SIMPLE, Difficulty.MEDIUM, Difficulty.HARD)}}


def took(policy, view, actions):
    """The id of the action the policy takes (None where it takes none) and why."""
    taken = policy.choose_action(view, actions)
    return (taken.action_id if taken else None), policy.decisions[-1].reason


# ---- what a card is worth kept ------------------------------------------------------------------------------------


class KeptTests(unittest.TestCase):
    def test_a_card_is_worth_what_its_kind_is_kept_for_and_more_where_it_is_the_last_of_what_keeps_the_computer_alive(self):
        engine, (shan, tao, sha, borrow) = seated("caocao", [("shan", None), ("tao", None), ("sha", None), ("borrow_sword", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual((kept_here(view, view.players[0], borrow, None), kept_here(view, view.players[0], sha, None)),
                         (2.5, 6))
        self.assertEqual((kept_here(view, view.players[0], shan, None), kept_here(view, view.players[0], tao, None)), (19, 20))
        two, (one, other, peach, other_peach) = seated("caocao", [("shan", None), ("shan", None), ("tao", None), ("tao", None)])
        view = two.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], one, None), kept_here(view, view.players[0], peach, None)), (9, 10))

    def test_a_second_kill_is_worth_little_kept_unless_the_computer_can_play_it(self):
        engine, (one, other) = seated("caocao", [("sha", None), ("sha", "clubs")])
        view = engine.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], one, None), kept_here(view, view.players[0], other, None)), (3, 3))
        put_equipment(engine, "P1", "crossbow")
        view = engine.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], one, None), kept_here(view, view.players[0], other, None)), (6, 6))
        engine, (one, other) = seated("zhangfei", [("sha", None), ("sha", "clubs")])
        view = engine.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], one, None), kept_here(view, view.players[0], other, None)), (6, 6))   # 咆哮

    def test_nothing_judges_for_the_last_peach_and_a_bagua_formation_does_for_the_last_flash(self):
        engine, (shan, tao) = seated("caocao", [("shan", None), ("tao", None)])
        view = engine.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], shan, None), kept_here(view, view.players[0], tao, None)), (19, 20))
        put_equipment(engine, "P1", "bagua_formation")
        view = engine.observation_for("P1")
        self.assertEqual((kept_here(view, view.players[0], shan, None), kept_here(view, view.players[0], tao, None)), (9, 20))

    def test_an_equipment_the_computer_wears_one_at_least_as_good_of_is_almost_spare(self):
        engine, (shield,) = seated("caocao", [("renwang_shield", None)])
        put_equipment(engine, "P1", "bagua_formation")
        view = engine.observation_for("P1")
        self.assertEqual(kept_here(view, view.players[0], shield, None), 2)                   # a worse armour than the one worn
        engine, (formation,) = seated("caocao", [("bagua_formation", None)])
        put_equipment(engine, "P1", "renwang_shield")
        view = engine.observation_for("P1")
        self.assertEqual(kept_here(view, view.players[0], formation, None), 9.5)               # a better one: worth keeping
        engine, (axe,) = seated("caocao", [("axe", None)])
        put_equipment(engine, "P1", "frost_sword")
        view = engine.observation_for("P1")
        self.assertEqual(kept_here(view, view.players[0], axe, None), 2)                      # as good as the one worn
        put_equipment(engine, "P1", "axe")
        view = engine.observation_for("P1")
        self.assertEqual(kept_here(view, view.players[0], axe, None), 24)                     # worn itself: what it does there (since #30)


# ---- a card of the hand as a 杀, a 过河拆桥, a 乐不思蜀 ------------------------------------------------------------


class LentCardTests(unittest.TestCase):
    def test_wusheng_is_worth_a_kill_less_what_the_red_card_is_worth_kept(self):
        engine, (shan, other, peach, again) = seated("guanyu", [("shan", None), ("shan", None), ("tao", None), ("tao", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("wusheng", "AI1", cards=[shan])), 51)
        self.assertEqual(skill_score(view, lent("wusheng", "AI1", cards=[peach])), 50)
        self.assertEqual(skill_score(seat(view, AI1={"hp": 1, "hand_count": 0}), lent("wusheng", "AI1", cards=[shan])), 98)
        self.assertEqual(skill_score(seat(view, AI1={"hp": 4, "hand_count": 4}), lent("wusheng", "AI1", cards=[shan])), 51)

    def test_longdan_is_worth_a_kill_less_what_the_dodge_is_worth_kept(self):
        engine, (shan,) = seated("zhaoyun", [("shan", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("longdan", "AI1", cards=[shan])), 41)          # the last 闪: 19
        engine, (one, other) = seated("zhaoyun", [("shan", None), ("shan", None)])
        self.assertEqual(skill_score(seat(engine.observation_for("P1")), lent("longdan", "AI1", cards=[one])), 51)
        put_equipment(engine, "P1", "bagua_formation")
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("longdan", "AI1", cards=[one])), 51)           # the 八卦阵 judges for it

    def test_the_spear_of_two_black_cards_is_never_spent_at_a_renwang_shield_and_two_of_different_colours_pass(self):
        engine, (black, red, peach, other) = seated("caocao", [("sha", "spades"), ("sha", "hearts"), ("tao", None), ("tao", None)])
        view = seat(engine.observation_for("P1"))
        shield = seat(view, AI1={"hp": 4, "hand_count": 4, "equipment_card_ids": (card_of("renwang_shield"),)})
        self.assertEqual(skill_score(seat(view, AI1={"hp": 4, "hand_count": 4}), lent("serpent_spear", "AI1", cards=[black, red])), 54)
        self.assertEqual(skill_score(shield, lent("serpent_spear", "AI1", cards=[black, red])), 54)    # no colour: the shield does not stop it
        self.assertEqual(skill_score(shield, lent("serpent_spear", "AI1", cards=[black, peach])), 47)    # red and black: no colour; a second 杀 is worth 3
        # of two colours there is none, whichever the set gives out first (the worth of the kill is asked with None)
        real, asked = ai_skills.kill_value, []
        with mock.patch.object(ai_skills, "kill_value", side_effect=lambda *args: asked.append(args[4]) or real(*args)):
            skill_score(shield, lent("serpent_spear", "AI1", cards=[black, peach]))
        self.assertEqual(asked, [None])
        engine, clubs = seated("caocao", [("sha", "spades"), ("sha", "clubs")])
        view = seat(engine.observation_for("P1"), AI1={"hp": 4, "hand_count": 4, "equipment_card_ids": (card_of("renwang_shield"),)})
        self.assertEqual(skill_score(view, lent("serpent_spear", "AI1", cards=clubs)), NEVER)      # two black at the shield: NEVER
        self.assertEqual(skill_score(seat(engine.observation_for("P1")), lent("serpent_spear", "AI1", cards=clubs)), 54)

    def test_a_lent_kill_is_not_played_at_a_seat_on_the_computer_s_side(self):
        engine, (shan, other) = seated("guanyu", [("shan", None), ("shan", None)], mode="five_player_identity")
        view = seat(engine.observation_for("P1"))
        self.assertEqual((skill_score(view, lent("wusheng", "AI1", cards=[shan])), skill_score(view, lent("wusheng", "AI2", cards=[shan])),
                          skill_score(view, lent("wusheng", "AI3", cards=[shan]))), (DECLINED, 63, 63))   # the rebels: 12 over the 杀, the lord's side going for them first (since #31)

    def test_a_real_kill_comes_before_one_a_skill_lends(self):
        engine, (red, peach, other) = seated("guanyu", [("sha", "hearts"), ("tao", None), ("tao", None)])
        view = seat(engine.observation_for("P1"))
        kill = GameAction(f"play:kill:{red.removeprefix('card:')}:AI1", "杀", ActionIntent("P1", card_id=red, target_ids=("AI1",)))
        self.assertEqual((skill_score(view, kill), skill_score(view, lent("wusheng", "AI1", cards=[peach]))), (None, 50))
        for name, policy in policies("guanyu").items():
            with self.subTest(policy=name):
                self.assertEqual(took(policy, view, (lent("wusheng", "AI1", cards=[peach]), kill))[0], kill.action_id)

    def test_qixi_and_guose_are_the_trick_less_the_card(self):
        engine, (black, spare) = seated("ganning", [("borrow_sword", "clubs"), ("tao", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("qixi", "AI1", cards=[black])), 48)
        self.assertEqual(skill_score(seat(view, AI1={"hp": 4, "hand_count": 1}), lent("qixi", "AI1", cards=[black])), 50)   # a hand of one card: 6 more
        self.assertEqual(skill_score(seat(view, AI1={"hp": 4, "hand_count": 4, "equipment_card_ids": (card_of("bagua_formation"),)}),
                                     lent("qixi", "AI1", cards=[black])), 56)
        engine, (peach, dodge) = seated("daqiao", [("tao", "diamonds"), ("shan", "diamonds")])
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("guose", "AI1", cards=[peach])), 39)       # 56 + 3 for the seat's skill: less the last 桃 (20)
        self.assertEqual(skill_score(view, lent("guose", "AI1", cards=[dodge])), 40)       # the last 闪: 19
        weak = seat(view, AI1={"hp": 4, "hand_count": 1})
        self.assertEqual((skill_score(weak, lent("guose", "AI1", cards=[peach])), skill_score(weak, lent("guose", "AI1", cards=[dodge]))),
                         (47, 48))                                                         # a seat with one card is worth 10 more
        engine, (diamond,) = seated("daqiao", [("shan", "diamonds")], mode="five_player_identity")
        self.assertEqual(skill_score(seat(engine.observation_for("P1")), lent("guose", "AI1", cards=[diamond])), DECLINED)   # the loyalist

    def test_jijiang_is_worth_a_kill_at_a_seat_against_the_lord_and_nothing_at_one_on_his_side(self):
        engine, _ = seated("liubei", [], mode="five_player_identity")
        view = seat(engine.observation_for("P1"))
        # ...and nothing at the turncoat while a rebel lives (since 2026-12-29: 74 until that day, a turncoat being nobody's ally)
        self.assertEqual([skill_score(view, lent("jijiang", who)) for who in ("AI1", "AI2", "AI3", "AI4")], [-10, 74, 74, -10])
        self.assertEqual(skill_score(seat(view, AI2={"hp": 2, "hand_count": 4}), lent("jijiang", "AI2")), 76)


# ---- what a skill does with cards of its own ----------------------------------------------------------------------


class RendeTests(unittest.TestCase):
    def wounded(self, cards):
        """The lord 刘备 (five vigour) wounded to two, ``cards`` in his hand; the view he has and his cards by kind."""
        engine, ids = seated("liubei", cards, mode="five_player_identity")
        engine._player("P1").hp = 2
        return set_players(seat(engine.observation_for("P1")), P1={"max_hp": 5}), dict(zip((kind for kind, _suit in cards), ids))

    def test_rende_gives_two_spare_cards_for_a_vigour_and_nothing_to_a_seat_not_on_its_side(self):
        cards = [("borrow_sword", None), ("lightning", None), ("shan", None), ("sha", None)]
        view, ids = self.wounded(cards)
        self.assertEqual((skill_score(view, lent("rende", "AI1", choice="choose")), skill_score(view, lent("rende", "AI2", choice="choose"))),
                         (45, DECLINED))                                                              # three vigour gone: 30 + 15
        self.assertEqual(skill_score(seat(view, AI3={"hp": 4, "hand_count": 4}), lent("rende", "AI3", choice="choose")), DECLINED)
        self.assertEqual(skill_score(seat(view, AI4={"hp": 4, "hand_count": 4}), lent("rende", "AI4", choice="choose")), DECLINED)
        one, _ids = self.wounded([("borrow_sword", None), ("tao", None), ("shan", None)])
        one = set_players(one, P1={"hp": 3})                                                     # the hand is not over
        self.assertEqual(skill_score(one, lent("rende", "AI1", choice="choose")), DECLINED)       # one card to spare is not two

    def test_rende_gives_what_the_end_of_the_turn_would_take_where_nothing_is_wounded(self):
        cards = [("borrow_sword", None), ("lightning", None), ("shan", None), ("sha", None)]
        engine, ids = seated("liubei", cards, mode="five_player_identity")
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("rende", "AI1", choice="choose")), DECLINED)      # four cards, five vigour: nothing to throw away
        over = set_players(view, P1={"hand_count": 6})
        self.assertEqual(skill_score(over, lent("rende", "AI1", choice="choose")), 4)
        self.assertEqual(skill_score(set_players(over, P1={"hand_count": 8}), lent("rende", "AI1", choice="choose")), 8)

    def test_rende_asks_which_cards_and_is_given_the_two_worth_the_least_kept(self):
        view, ids = self.wounded([("borrow_sword", None), ("lightning", None), ("shan", None), ("sha", None)])
        options = tuple(option(f"rende:{card}", "give", card) for card in ids.values())
        # the 闪电 (1) before the 借刀杀人 (2.5): the card worth the least kept first
        self.assertEqual(answer(view, asked("rende_cards", *options, most=4, target_id="AI1")),
                         ((f"rende:{ids['lightning']}", f"rende:{ids['borrow_sword']}"), "two_spare_cards_for_a_vigour"))
        self.assertEqual(answer(set_players(view, P1={"hp": 5, "hand_count": 6}), asked("rende_cards", *options, most=4, target_id="AI1")),
                         (f"rende:{ids['lightning']}", "what_the_turn_would_take_goes_to_a_seat_on_my_side"))
        # three to throw away and two to spare: the two, and no card that is worth keeping (the 杀)
        self.assertEqual(answer(set_players(view, P1={"hp": 5, "hand_count": 8}), asked("rende_cards", *options, most=4, target_id="AI1")),
                         ((f"rende:{ids['lightning']}", f"rende:{ids['borrow_sword']}"), "what_the_turn_would_take_goes_to_a_seat_on_my_side"))
        for name, policy in policies("liubei").items():
            with self.subTest(policy=name):
                self.assertEqual(took(policy, view, (lent("rende", "AI2", choice="choose"), lent("rende", "AI1", choice="choose")))[0],
                                 "skill:rende:AI1")


class ZhihengTests(unittest.TestCase):
    def test_zhiheng_exchanges_what_is_worth_less_than_a_card_not_seen_and_nothing_where_nothing_is(self):
        engine, (borrow, lightning, peach, shan) = seated("sunquan", [("borrow_sword", None), ("lightning", None), ("tao", None), ("shan", None)])
        view = engine.observation_for("P1")
        ask = lent("zhiheng", choice="choose")
        self.assertEqual((skill_score(view, ask), skill_score(seat(view, P1={"hand_count": 4}), ask)), (8, 8))   # (6 - 2.5) + (6 - 1)
        engine, (one, other) = seated("sunquan", [("tao", None), ("shan", None)])
        self.assertEqual(skill_score(engine.observation_for("P1"), ask), DECLINED)
        engine, (one, other) = seated("sunquan", [("sha", None), ("sha", "clubs")])
        view = engine.observation_for("P1")
        self.assertEqual(skill_score(view, ask), 6)                                   # a second 杀 is worth 3 kept: (6 - 3) twice
        put_equipment(engine, "P1", "crossbow")
        self.assertEqual(skill_score(engine.observation_for("P1"), ask), DECLINED)     # with a 诸葛连弩 both are worth 6

    def test_zhiheng_asks_which_cards_and_is_given_exactly_those(self):
        engine, ids = seated("sunquan", [("borrow_sword", None), ("lightning", None), ("tao", None), ("shan", None)])
        view = engine.observation_for("P1")
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids)
        self.assertEqual(answer(view, asked("zhiheng_cards", *options, most=4)),
                         ((f"discard:{ids[0]}", f"discard:{ids[1]}"), "what_is_worth_less_than_a_card_not_seen"))


class QingnangTests(unittest.TestCase):
    def test_qingnang_heals_a_wounded_seat_on_the_computer_s_side_for_the_card_worth_the_least_kept(self):
        engine, ids = seated("huatuo", [("shan", None), ("borrow_sword", None)], mode="five_player_identity")
        view = seat(engine.observation_for("P1"))
        ask = lent("qingnang", "AI1", choice="choose")
        wound = seat(view, AI1={"hp": 2, "max_hp": 4})
        self.assertEqual(skill_score(wound, ask), 36)                                          # less the 借刀杀人 (2), not the first card
        self.assertEqual(skill_score(seat(view, AI2={"hp": 2, "max_hp": 4}), lent("qingnang", "AI2", choice="choose")), DECLINED)
        self.assertEqual(skill_score(view, ask), DECLINED)                                      # nothing to heal
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids)
        self.assertEqual(answer(view, asked("qingnang_cost", *options)), (f"discard:{ids[1]}", "the_cards_worth_least_kept"))

    def test_qingnang_heals_a_hidden_seat_by_what_is_believed_of_it_and_never_for_a_card_worth_more_than_the_heal(self):
        engine, (spare,) = seated("huatuo", [("borrow_sword", None)], mode="five_player_identity", public=False)
        view = seat(engine.observation_for("P1"))
        ask = lent("qingnang", "AI2", choice="choose")
        wounded = seat(view, AI2={"hp": 2, "max_hp": 4})
        self.assertEqual(skill_score(wounded, ask), DECLINED)                                   # by the roles that are left: one in three
        believed = {**role_priors(view), "AI2": {"loyalist": 0.75, "rebel": 0.25}}
        self.assertEqual(skill_score(wounded, ask, believed), 26)                               # three quarters of 38, less 2
        dear, (peach,) = seated("huatuo", [("tao", None)], mode="five_player_identity", public=False)
        view = seat(dear.observation_for("P1"))
        half = {**role_priors(view), "AI2": {"loyalist": 0.5, "rebel": 0.5}}
        self.assertEqual(skill_score(seat(view, AI2={"hp": 2, "max_hp": 4}), ask, half), DECLINED)   # half of 38 is less than the last 桃


class JieyinTests(unittest.TestCase):
    def test_jieyin_heals_the_computer_and_a_wounded_male_seat_on_its_side_for_two_cards(self):
        engine, ids = seated("sunshangxiang", [("borrow_sword", None), ("lightning", None), ("shan", None)], mode="five_player_identity")
        engine._player("P1").hp = 2
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(seat(view, AI1={"hp": 3}), lent("jieyin", "AI1", choice="choose")), 66)
        self.assertEqual(skill_score(seat(view, AI2={"hp": 3}), lent("jieyin", "AI2", choice="choose")), DECLINED)
        self.assertEqual(skill_score(seat(set_players(view, P1={"hp": 4}), AI1={"hp": 3}), lent("jieyin", "AI1", choice="choose")), 28)
        self.assertEqual(skill_score(seat(view, AI4={"hp": 3}), lent("jieyin", "AI4", choice="choose")), DECLINED)   # a turncoat is nobody's ally
        self.assertEqual(skill_score(seat(view, AI1={"hp": 4}), lent("jieyin", "AI1", choice="choose")), DECLINED)     # the seat is whole
        self.assertEqual(skill_score(set_players(seat(view, AI1={"hp": 3}), P1={"hand_count": 1}), lent("jieyin", "AI1", choice="choose")),
                         DECLINED)                                                              # one card is not two
        dear, _ids = seated("sunshangxiang", [("tao", None), ("shan", None), ("borrow_sword", None)], mode="five_player_identity")
        self.assertEqual(skill_score(seat(dear.observation_for("P1"), AI1={"hp": 3}), lent("jieyin", "AI1", choice="choose")), 10)
        dear, _ids = seated("sunshangxiang", [("tao", None), ("shan", None)], mode="five_player_identity")
        self.assertEqual(skill_score(seat(dear.observation_for("P1"), AI1={"hp": 3}), lent("jieyin", "AI1", choice="choose")),
                         DECLINED)                                                              # 32 for the last 桃 and the last 闪: not worth it
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids)
        self.assertEqual(answer(view, asked("jieyin_cost", *options, least=2, most=2)),
                         ((f"discard:{ids[1]}", f"discard:{ids[0]}"), "the_cards_worth_least_kept"))   # the 闪电 before the 借刀杀人


class KurouTests(unittest.TestCase):
    def test_kurou_is_taken_only_while_there_is_vigour_to_give(self):
        engine, ids = seated("huanggai", [])
        view = engine.observation_for("P1")
        ask = lent("kurou")
        self.assertEqual(skill_score(set_players(view, P1={"hp": 4, "hand_count": 0}), ask), 36)
        self.assertEqual(skill_score(set_players(view, P1={"hp": 4, "hand_count": 3}), ask), 24)
        self.assertEqual(skill_score(set_players(view, P1={"hp": 3, "hand_count": 3}), ask), DECLINED)
        self.assertEqual(skill_score(set_players(view, P1={"hp": 2, "hand_count": 3}), ask), DECLINED)


class LijianTests(unittest.TestCase):
    def setUp(self):
        self.engine, self.ids = seated("diaochan", [("borrow_sword", None)], mode="five_player_identity")
        self.view = seat(self.engine.observation_for("P1"))
        self.card = self.ids[0]

    def test_lijian_is_worth_the_damage_expected_between_two_seats_against_the_computer_and_nothing_between_one_on_its_side(self):
        self.assertEqual(skill_score(self.view, lent("lijian", "AI2", "AI3", cards=[self.card])), 38)
        self.assertEqual(skill_score(self.view, lent("lijian", "AI2", "AI4", cards=[self.card])), DECLINED)     # the turncoat is not struck while a rebel lives
        # a loyalist and a rebel: both take their chance of the wound, so the loyalist is never set on one (since
        # 2026-12-29: until that day the duel was worth 11, the rebel beginning -- and a loyalist set the lord on a
        # rebel five times in four hundred games)
        self.assertEqual(skill_score(self.view, lent("lijian", "AI1", "AI2", cards=[self.card])), DECLINED)
        self.assertEqual(skill_score(self.view, lent("lijian", "AI1", "AI3", cards=[self.card])), DECLINED)
        self.assertEqual(skill_score(seat(self.view, AI1={"hp": 4, "hand_count": 0}), lent("lijian", "AI1", "AI2", cards=[self.card])), DECLINED)
        self.assertEqual(skill_score(seat(self.view, AI2={"hp": 1, "hand_count": 4}), lent("lijian", "AI2", "AI3", cards=[self.card])), 59)
        engine, (card,) = seated("diaochan", [("borrow_sword", None)], mode="five_player_identity",
                                 roles=("loyalist", "lord", "loyalist", "rebel", "turncoat"))
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("lijian", "AI1", "AI2", cards=[card])), DECLINED)     # the lord and a fellow loyalist

    def test_lijian_asks_who_begins_and_the_duel_is_arranged_by_where_its_damage_is_wanted(self):
        """AI1 is the computer's loyalist and AI2 a rebel: the one to be hurt is the one that runs out of 杀 first, so
        the rebel begins where it is the weaker (it runs out first then), and the loyalist where the rebel is the
        stronger."""
        one, other = option("initiator:AI1", "target", "AI1"), option("initiator:AI2", "target", "AI2")
        reason = "begins_who_puts_the_damage_where_the_computer_wants_it"
        self.assertEqual(answer(seat(self.view, AI1={"hand_count": 4}, AI2={"hand_count": 1}), asked("lijian_initiator", one, other)),
                         ("initiator:AI2", reason))
        self.assertEqual(answer(seat(self.view, AI1={"hand_count": 1}, AI2={"hand_count": 4}), asked("lijian_initiator", one, other)),
                         ("initiator:AI2", reason))
        self.assertEqual(answer(seat(self.view, AI2={"hand_count": 1}, AI3={"hand_count": 4}), asked("lijian_initiator", other, option("initiator:AI3", "target", "AI3")))[0],
                         "initiator:AI2")                                                 # two rebels: the weaker one begins and is the likelier to be hurt
        self.assertEqual(answer(seat(self.view), asked("lijian_initiator", one)), ("initiator:AI1", reason))


class FanjianTests(unittest.TestCase):
    def test_fanjian_is_worth_three_quarters_of_a_kill_at_the_seat_less_the_card_it_keeps(self):
        engine, ids = seated("zhouyu", [("sha", None)])
        view = seat(engine.observation_for("P1"))
        ask = lent("fanjian", "AI1")
        self.assertEqual(skill_score(view, ask), 22)
        self.assertEqual(skill_score(hero(seat(view), "AI1", "xiahoudun"), ask), 13)      # 刚烈: three times in four it costs the computer
        engine, ids = seated("zhouyu", [("sha", None)], mode="five_player_identity", roles=("rebel", "lord", "loyalist", "rebel", "turncoat"))
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("fanjian", "AI1")), 41)                    # the lord: the rebels win when he falls
        self.assertEqual(skill_score(view, lent("fanjian", "AI2")), 22)
        self.assertEqual(skill_score(view, lent("fanjian", "AI3")), DECLINED)               # a fellow rebel
        self.assertEqual(skill_score(view, lent("fanjian", "AI4")), 22)


# -- the questions the skills ask ------------------------------------------------------------------------------------


class TriggerTests(unittest.TestCase):
    def test_the_triggers_that_cost_nothing_are_set_off(self):
        engine, _ = seated("guojia", [])
        view = engine.observation_for("P1")
        for kind in ("jizhi", "tiandu"):
            with self.subTest(kind=kind):
                self.assertEqual(answer(view, asked(kind, option("pass", "pass"), option("yes", "yes"))),
                                 ("yes", "the_trigger_costs_nothing"))
        self.assertEqual(answer(view, asked("ganglie_trigger", option("yes", "trigger"), option("pass", "pass"))),
                         ("yes", "the_trigger_costs_nothing"))

    def test_keji_keeps_the_hand_while_it_is_one_a_turn_can_use_and_lets_a_larger_one_be_discarded(self):
        # 吕蒙 by 克己 never threw a card away and came to hold sixty-eight -- every 杀 of the game: the others had none
        # to attack with and the game never ended (one of the 1,800 recorded games, 300 turns)
        engine, _ = seated("lvmeng", [])
        view = engine.observation_for("P1")
        ask = asked("keji", option("yes", "yes"), option("pass", "pass"))
        self.assertEqual(answer(set_players(view, P1={"hand_count": 10}), ask), ("yes", "the_trigger_costs_nothing"))
        self.assertEqual(answer(set_players(view, P1={"hand_count": 11}), ask), ("pass", "the_hand_is_large_enough_to_discard"))


class GuanxingTests(unittest.TestCase):
    POOL = ("tao", "shan", "sha", "borrow_sword", "lightning")
    """What 观星 saw, in the order it saw it."""

    def scene(self, mode="duel"):
        engine, _ = seated("zhugeliang", [], mode=mode)
        return engine.observation_for("P1"), [card_of(kind) for kind in self.POOL]

    def ordering(self, view, pool, taken, kind="guanxing_order"):
        left = [card for card in pool if card not in taken]
        if kind == "guanxing_order":
            return asked(kind, option("done", "done"), *(option(f"top:{card}", "top", card) for card in left), pool=tuple(pool), top=tuple(taken))
        return asked(kind, *(option(f"bottom:{card}", "bottom", card) for card in left), pool=tuple(pool), top=tuple(taken))

    def test_guanxing_puts_the_best_two_where_the_computer_draws_and_the_worst_where_the_seat_against_it_does(self):
        view, pool = self.scene()
        self.assertEqual(answer(view, self.ordering(view, pool, [])), (f"top:{pool[0]}", "by_the_plan_of_guanxing"))
        self.assertEqual(answer(view, self.ordering(view, pool, pool[:1]))[0], f"top:{pool[1]}")
        self.assertEqual(answer(view, self.ordering(view, pool, pool[:2]))[0], f"top:{pool[4]}")          # the enemy draws the 闪电
        self.assertEqual(answer(view, self.ordering(view, pool, pool[:2] + [pool[4]]))[0], f"top:{pool[3]}")
        self.assertEqual(answer(view, self.ordering(view, pool, pool[:2] + [pool[4], pool[3]])), ("done", "by_the_plan_of_guanxing"))
        self.assertEqual(answer(view, self.ordering(view, pool, pool[:2] + [pool[4], pool[3]], kind="guanxing_bottom_order")),
                         (f"bottom:{pool[2]}", "by_the_plan_of_guanxing"))

    def test_where_a_seat_on_the_computer_s_side_draws_next_it_is_given_a_good_card(self):
        view, pool = self.scene("five_player_identity")
        taken = []
        for _ in pool:
            following = answer(seat(view), self.ordering(view, pool, taken))[0]
            taken.append(next(card for card in pool if f"top:{card}" == following))
        self.assertEqual(taken, [pool[0], pool[1], pool[2], pool[3], pool[4]])              # 桃 and 闪 to the computer, 杀 to its loyalist
        self.assertIsNone(skill_option(seat(view), self.ordering(view, pool, taken, kind="guanxing_bottom_order")))   # nothing is left for the bottom


class TuxiTests(unittest.TestCase):
    def test_tuxi_takes_from_the_seats_against_the_computer_that_hold_the_most_and_draws_where_there_is_none(self):
        engine, _ = seated("zhangliao", [], mode="five_player_identity")
        view = seat(engine.observation_for("P1"))
        cards = {who: {"hand_count": count} for who, count in (("AI1", 4), ("AI2", 5), ("AI3", 2), ("AI4", 3))}
        armed = asked("tuxi", option("yes", "yes"), option("pass", "pass"))
        self.assertEqual(answer(seat(view, **cards), armed), ("yes", "the_trigger_costs_nothing"))
        one = {**cards, "AI2": {"hand_count": 0}, "AI3": {"hand_count": 1}, "AI4": {"hand_count": 0}}
        self.assertEqual(answer(seat(view, **one), armed), ("pass", "the_cards_drawn_are_worth_more"))
        big = {**cards, "AI2": {"hand_count": 0}, "AI3": {"hand_count": 5}, "AI4": {"hand_count": 0}}
        self.assertEqual(answer(seat(view, **big), armed), ("yes", "the_trigger_costs_nothing"))
        two = {**cards, "AI2": {"hand_count": 0}, "AI3": {"hand_count": 2}, "AI4": {"hand_count": 0}}
        self.assertEqual(answer(seat(view, **two), armed), ("pass", "the_cards_drawn_are_worth_more"))     # one seat with two cards
        targets = asked("tuxi_targets", *(option(f"target:{who}", "target", who) for who in ("AI1", "AI2", "AI3", "AI4")), most=2)
        self.assertEqual(answer(seat(view, **cards), targets), (("target:AI2", "target:AI3"), "the_seats_against_it_that_hold_the_most"))    # the turncoat is left out while a rebel lives
        # what is believed of a hidden seat stands before how much it holds: the seat nine in ten believed a rebel,
        # with five cards, before the certain rebel with three (until #31 a quarter believed an ally was taken from
        # too); a seat a quarter believed an ally is left alone altogether (``ai_beliefs.is_against``)
        hidden, _ = seated("zhangliao", [], mode="five_player_identity", public=False)
        view = seat(hidden.observation_for("P1"))
        held = {who: {"hand_count": count} for who, count in (("AI1", 0), ("AI2", 3), ("AI3", 5), ("AI4", 0))}
        beliefs = lambda ai3: {**role_priors(view), "AI2": {"rebel": 1.0}, "AI3": ai3}
        self.assertEqual(skill_option(seat(view, **held), targets, beliefs({"rebel": 0.9, "loyalist": 0.1})),
                         (("target:AI3", "target:AI2"), "the_seats_against_it_that_hold_the_most"))
        # three in four a rebel is struck too, since 2026-12-29 (the lord goes for a seat believed a rebel
        # ``REBEL_SUSPECT`` surely; until that day a quarter believed an ally was left alone)
        self.assertEqual(skill_option(seat(view, **held), targets, beliefs({"rebel": 0.75, "loyalist": 0.25})),
                         (("target:AI3", "target:AI2"), "the_seats_against_it_that_hold_the_most"))
        self.assertEqual(skill_option(seat(view, **held), targets, beliefs({"rebel": 0.74, "loyalist": 0.26})),
                         ("target:AI2", "the_seats_against_it_that_hold_the_most"))


class GuicaiTests(unittest.TestCase):
    def test_guicai_is_not_played_on_a_judgement_the_computer_cannot_see(self):
        engine, ids = seated("simayi", [("sha", None)])
        view = engine.observation_for("P1")
        self.assertEqual(answer(view, asked("guicai", option("pass", "pass"), option(f"replace:{ids[0]}", "replace", ids[0]))),
                         ("pass", "the_judgement_is_not_seen"))


class GanglieTests(unittest.TestCase):
    def test_before_ganglie_the_computer_gives_two_spare_cards_or_a_vigour(self):
        engine, ids = seated("caocao", [("borrow_sword", None), ("lightning", None), ("tao", None)])
        view = engine.observation_for("P1")
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids) + (option("damage", "damage"),)
        self.assertEqual(answer(view, asked("ganglie", *options, least=1, most=2)), ((f"discard:{ids[1]}", f"discard:{ids[0]}"),
                                                                           "two_spare_cards_before_a_vigour"))   # the 闪电 first
        self.assertEqual(answer(seat(view, P1={"hp": 2}), asked("ganglie", *options, least=1, most=2))[1], "two_spare_cards_before_a_vigour")
        engine, ids = seated("caocao", [("tao", None), ("shan", None), ("sha", None)])
        view = engine.observation_for("P1")
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids) + (option("damage", "damage"),)
        self.assertEqual(answer(view, asked("ganglie", *options, least=1, most=2)), ("damage", "a_vigour_before_two_cards"))
        self.assertEqual(answer(seat(view, P1={"hp": 2}), asked("ganglie", *options, least=1, most=2)), ("damage", "a_vigour_before_two_cards"))
        self.assertEqual(answer(seat(view, P1={"hp": 1}), asked("ganglie", *options, least=1, most=2))[1], "two_spare_cards_before_a_vigour")
        engine, ids = seated("caocao", [("renwang_shield", None), ("borrow_sword", None), ("tao", None), ("tao", None)])
        view = engine.observation_for("P1")
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids) + (option("damage", "damage"),)
        self.assertEqual(answer(seat(view, P1={"hp": 2}), asked("ganglie", *options, least=1, most=2))[1], "two_spare_cards_before_a_vigour")
        self.assertEqual(answer(seat(view, P1={"hp": 3}), asked("ganglie", *options, least=1, most=2)), ("damage", "a_vigour_before_two_cards"))
        self.assertEqual(answer(view, asked("ganglie", *options, least=1, most=2)), ("damage", "a_vigour_before_two_cards"))   # 11.5 kept at four vigour


class LiuliTests(unittest.TestCase):
    ROLES = ("lord", "rebel", "rebel", "loyalist", "loyalist")
    """A scene where the seats against the computer are the next one and the one after it."""

    def scene(self):
        engine, ids = seated("daqiao", [("borrow_sword", None), ("shan", None)], mode="five_player_identity", roles=self.ROLES)
        return engine, ids, seat(engine.observation_for("P1"))

    def asked(self, ids, source="AI1"):
        return asked("liuli", option("pass", "pass"), *(option(f"discard:{card}", "discard", card) for card in ids),
                     source_id=source, original_target_id="P1")

    def test_liuli_sends_the_kill_on_to_a_seat_against_the_computer_where_one_is_in_reach(self):
        engine, ids, view = self.scene()
        self.assertEqual(answer(view, self.asked(ids)), ("pass", "no_seat_against_the_computer_is_in_reach"))
        weapon = put_equipment(engine, "P1", "qinggang_sword")
        view = seat(engine.observation_for("P1"))
        self.assertEqual(answer(view, self.asked(ids + [weapon])), (f"discard:{ids[0]}", "the_kill_goes_on_to_a_seat_against_the_computer"))
        targets = asked("liuli_target", *(option(f"target:{who}", "target", who) for who in ("AI2", "AI3", "AI4")), source_id="AI1")
        self.assertEqual(answer(view, targets), ("target:AI2", "the_seat_against_the_computer_that_is_easiest_to_hurt"))
        near_dying = seat(view, AI3={"hp": 1, "hand_count": 0})
        self.assertEqual(answer(near_dying, targets), ("target:AI2", "the_seat_against_the_computer_that_is_easiest_to_hurt"))  # never a loyalist
        walled = hero(seat(view, AI2={"hp": 4, "hand_count": 0}), "AI2", "zhugeliang")
        self.assertEqual(answer(walled, self.asked(ids)), ("pass", "no_seat_against_the_computer_is_in_reach"))              # 空城: the 杀 would not go on

    def test_the_reach_is_the_computer_s_attack_range_and_nothing_more(self):
        """A 青釭剑 reaches two.  The rebel next to the computer threw the 杀 (spared), the other is two seats away
        behind a +1 马 -- three: out of reach, and the card is kept.  (Until 2026-12-29 the rule added the weapon's
        reach to one, and thought such a seat within reach.)"""
        engine, ids, _view = self.scene()
        put_equipment(engine, "P1", "qinggang_sword")
        put_equipment(engine, "AI2", "jueying")
        view = seat(engine.observation_for("P1"))
        self.assertEqual(dict(view.distances_from_viewer), {"P1": 0, "AI1": 1, "AI2": 3, "AI3": 2, "AI4": 1})
        self.assertEqual(answer(view, self.asked(ids)), ("pass", "no_seat_against_the_computer_is_in_reach"))

    def test_liuli_does_not_throw_away_what_keeps_the_seat_in_reach(self):
        engine, ids, view = self.scene()
        horse = put_equipment(engine, "P1", "chitu")                    # a −1 马: the seat two away is in reach by it
        view = seat(engine.observation_for("P1"))
        passing = ("pass", "no_seat_against_the_computer_is_in_reach")
        self.assertEqual(answer(view, self.asked(ids))[0], f"discard:{ids[0]}")
        self.assertEqual(answer(view, self.asked([horse])), passing)
        put_equipment(engine, "P1", "qinggang_sword")
        view = seat(engine.observation_for("P1"))
        self.assertEqual(answer(view, self.asked([ids[1]]))[0], f"discard:{ids[1]}")
        weapon = next(card for card in engine._zone("P1.equipment").card_ids if card != horse)
        self.assertEqual(answer(view, self.asked([weapon])), passing)


# -- a 闪 or a 杀 asked for ------------------------------------------------------------------------------------------


class LentAnswerTests(unittest.TestCase):
    def test_the_kill_of_the_hand_answers_and_else_the_cheapest_of_what_a_skill_lends(self):
        engine, (sha, shan) = seated("zhaoyun", [("sha", None), ("shan", None)])
        view = engine.observation_for("P1")
        options = (option("pass", "pass"), option(f"kill:{sha}", "kill", sha), option(f"longdan:{shan}", "kill", shan))
        self.assertEqual(answer(view, asked("duel_kill", *options)), (f"kill:{sha}", "prefer_kill"))
        self.assertEqual(lent_answer(view, asked("duel_kill", options[0], options[2])), None)       # the last 闪 at four vigour
        self.assertEqual(answer(seat(view, P1={"hp": 2}), asked("duel_kill", options[0], options[2])),
                         (f"longdan:{shan}", "a_card_lent_its_kind"))
        dodges = (option("pass", "pass"), option(f"longdan:{sha}", "flash", sha), option(f"flash:{shan}", "flash", shan))
        self.assertEqual(answer(view, asked("flash", *dodges)), (f"flash:{shan}", "prefer_flash"))

    def test_wusheng_and_qingguo_offer_the_card_worth_the_least_kept_and_the_spear_two_spare_ones(self):
        engine, (peach, garden) = seated("guanyu", [("tao", None), ("peach_garden", "hearts")])
        view = engine.observation_for("P1")
        options = (option("pass", "pass"), option(f"wusheng:{peach}", "kill", peach), option(f"wusheng:{garden}", "kill", garden))
        self.assertEqual(answer(view, asked("duel_kill", *options)), (f"wusheng:{garden}", "a_card_lent_its_kind"))
        engine, (black, peach) = seated("zhenji", [("sha", "clubs"), ("tao", None)])
        view = engine.observation_for("P1")
        self.assertEqual(answer(view, asked("flash", option("pass", "pass"), option(f"qingguo:{black}", "flash", black))),
                         (f"qingguo:{black}", "a_card_lent_its_kind"))
        engine, (borrow, lightning, shan) = seated("caocao", [("borrow_sword", None), ("lightning", None), ("shan", None)])
        view = engine.observation_for("P1")
        self.assertEqual(answer(view, asked("duel_kill", option("pass", "pass"), option("serpent_spear", "kill"))),
                         ("serpent_spear", "a_card_lent_its_kind"))
        engine, (peach, shan) = seated("caocao", [("tao", None), ("shan", None)])
        spear = asked("duel_kill", option("pass", "pass"), option("serpent_spear", "kill"))
        self.assertIsNone(lent_answer(engine.observation_for("P1"), spear))               # the last 桃 and the last 闪 at four vigour
        self.assertEqual(answer(seat(engine.observation_for("P1"), P1={"hp": 1}), spear), ("serpent_spear", "a_card_lent_its_kind"))

    def test_what_a_skill_of_the_wild_kingdom_lends_is_answered_by_what_the_card_costs_kept_here(self):
        # a skill of the wild kingdom lends an area card, a swap or 猛攻's own doing: since 2026-12-16 (#33) the
        # cheapest kept answers, and the offer that costs no card at all before it
        engine, (peach, kill) = seated("caocao", [("tao", None), ("sha", None)])
        view = engine.observation_for("P1")
        lent = (option("zashua:card:1", "flash", peach), option("zashua:card:2", "flash", kill))
        self.assertEqual(answer(view, asked("flash", option("pass", "pass"), *lent)), ("zashua:card:2", "a_card_a_skill_lends"))
        self.assertIsNone(lent_answer(view, asked("flash", option("pass", "pass"))))
        # where the answer would cost more than twice what a spare card is worth kept, it is passed -- as for the
        # cards lent their kind by a skill of a standard hero -- and taken where the computer is down to two vigour
        spear = asked("duel_kill", option("pass", "pass"), option("zashua:card:3", "kill", peach))
        self.assertIsNone(lent_answer(view, spear))
        self.assertEqual(lent_answer(seat(engine.observation_for("P1"), P1={"hp": 1}), spear),
                         ("zashua:card:3", "a_card_a_skill_lends"))
        # 猛攻's offer is the skill's own doing: it costs no card and is answered before a card that costs
        menggong = asked("duel_kill", option("pass", "pass"), option("zashua:card:4", "kill", kill),
                         option("menggong", "kill", None))
        self.assertEqual(answer(view, menggong), ("menggong", "a_card_a_skill_lends"))


class DiscardTests(unittest.TestCase):
    def test_what_is_thrown_away_is_what_is_worth_the_least_kept_at_every_difficulty(self):
        engine, ids = seated("caocao", [("sha", None), ("sha", "clubs"), ("borrow_sword", None), ("tao", None), ("shan", None)])
        view = engine.observation_for("P1")
        options = tuple(option(f"discard:{card}", "discard", card) for card in ids)
        request = asked("discard", *options, least=2, most=2)
        for name, policy in policies("caocao").items():
            with self.subTest(policy=name):
                self.assertEqual(answer(view, request, policy), ((f"discard:{ids[2]}", f"discard:{min(ids[0], ids[1])}"),
                                                                  "the_cards_worth_least_kept"))
        engine, ids = seated("caocao", [("tao", None), ("tao", None), ("shan", None), ("borrow_sword", None)])
        view = engine.observation_for("P1")
        request = asked("discard", *(option(f"discard:{card}", "discard", card) for card in ids), least=2, most=2)
        for name, policy in policies("caocao").items():
            with self.subTest(policy=name):
                self.assertEqual(answer(view, request, policy),
                                 ((f"discard:{ids[3]}", f"discard:{min(ids[0], ids[1])}"), "the_cards_worth_least_kept"))   # a second 桃, never the last 闪


# -- what the skills on the table change for a card ------------------------------------------------------------------


class SkillsOfTheTableTests(unittest.TestCase):
    def test_hurting_a_seat_that_has_ganglie_yiji_or_jianxiong_is_worth_less(self):
        # the price of wounding comes off a 杀, a 决斗 and a 反间; until 2026-12-16 the computer had none for the skills
        # of the seat it hurt (the hard computer's own layer had one for 刚烈 alone)
        engine, (red,) = seated("caocao", [("sha", "hearts")])
        view = seat(engine.observation_for("P1"))
        kill = GameAction(f"play:kill:{red.removeprefix('card:')}:AI1", "杀", ActionIntent("P1", card_id=red, target_ids=("AI1",)))
        at = lambda hero_id, **own: card_score(hero(set_players(view, **own), "AI1", hero_id), kill)
        self.assertEqual((at("zhangfei"), at("xiahoudun"), at("guojia"), at("caocao"), at("simayi")),
                         (60, 48, 54, 57, 60))
        worn = {"equipment_card_ids": (card_of("renwang_shield"),)}
        self.assertEqual((at("simayi", P1=worn), at("zhangfei", P1=worn)), (54, 60))      # 反馈 takes a card of the computer's equipment
        engine, _ = seated("zhouyu", [("sha", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual((skill_score(view, lent("fanjian", "AI1")), skill_score(hero(view, "AI1", "xiahoudun"), lent("fanjian", "AI1"))),
                         (22, 13))
        engine, (one, other) = seated("caocao", [("sha", None), ("sha", None)])
        view = seat(engine.observation_for("P1"))
        duel = play("duel", None, "AI1")
        self.assertEqual([card_score(hero(view, "AI1", hero_id), duel) for hero_id in ("zhangfei", "xiahoudun", "guojia", "caocao")],
                         [46, 34, 40, 43])

    def test_jizhi_wushuang_and_xiaoji_change_what_a_card_is_worth_to_the_one_who_has_them(self):
        engine, (trick,) = seated("huangyueying", [("dismantle", None)])
        view = seat(engine.observation_for("P1"))
        kinds = ("sha", "duel", "dismantle", "draw_two", "harvest", "peach_garden", "indulgence", "lightning")
        self.assertEqual([_by_own_skills(view, view.players[0], play(kind, None, "AI1")) for kind in kinds],
                         [0, 6, 6, 6, 6, 6, 0, 0])                                           # 集智: every trick but the delayed ones
        self.assertEqual(card_score(view, play("dismantle", trick, "AI1")), 56)
        engine, (red,) = seated("lvbu", [("sha", "hearts")])
        view = seat(engine.observation_for("P1"))
        self.assertEqual([_by_own_skills(view, view.players[0], action)
                          for action in (play("sha", red, "AI1"), play("duel", None, "AI1"), play("dismantle", None, "AI1"))],
                         [12, 12, 0])                                                        # 无双: the 杀 and the 决斗
        self.assertEqual((card_score(view, play("sha", red, "AI1")), card_score(hero(view, "P1", "zhangfei"), play("sha", red, "AI1"))),
                         (72, 60))
        engine, (shield,) = seated("sunshangxiang", [("renwang_shield", None)])
        put_equipment(engine, "P1", "bagua_formation")
        view = engine.observation_for("P1")
        swapping = equip("renwang_shield", shield)
        self.assertEqual((card_score(view, swapping), card_score(hero(view, "P1", "daqiao"), swapping)),
                         (11, -1))                                                           # 枭姬: two cards as the armour goes

    def test_what_a_card_lends_is_worth_at_any_seat_and_the_middle_computer_lends_it_by_what_it_believes(self):
        engine, (black,) = seated("ganning", [("borrow_sword", "clubs")])
        view = seat(engine.observation_for("P1"))
        ask = lent("qixi", "AI1", cards=[black])
        self.assertEqual((skill_score(view, ask), skill_score(view, ask, believes(view))), (48, 48))
        engine, (red,) = seated("guanyu", [("tao", None)])
        view = seat(engine.observation_for("P1"))
        self.assertEqual(skill_score(view, lent("wusheng", "AI1", cards=[red])), 40)      # the last 桃: 20


class PipelineOfTheSkillsTests(unittest.TestCase):
    def test_a_skill_of_a_standard_hero_is_taken_for_its_value_and_one_of_the_wild_kingdom_for_what_it_says(self):
        engine, _ = seated("huanggai", [])
        view = set_players(seat(engine.observation_for("P1")), P1={"hp": 4, "hand_count": 0})
        ask = lent("kurou")
        for level in (Difficulty.SIMPLE, Difficulty.MEDIUM, Difficulty.HARD):
            policy = StrategicAI(difficulty=level, personality=make_personality_profile("huanggai", 3))
            with self.subTest(level=level.value):
                self.assertEqual(took(policy, view, (ask,)), ("skill:kurou", "skill"))
        self.assertEqual(SimpleAI().choose_action(view, (ask,)), ask)
        wild = GameAction("skill:yingxi:AI1", "影袭", ActionIntent("P1", skill_id="yingxi", target_ids=("AI1",)))
        self.assertEqual(skill_score(view, wild), None)
        # 影袭 is worth what it does by what the view shows (``ai_wild``, since #33): declined at a seat of four
        # vigour it would hit back, worth the blow at one of one
        self.assertEqual(_scored(view, wild, None, (wild,)), ("wild", DECLINED))
        self.assertEqual(_scored(seat(view, AI1={"hp": 1}), wild, None, (wild,)), ("wild", 12))
        told = GameAction("skill:yuzhi", "预知", ActionIntent("P1", skill_id="yuzhi"))
        self.assertEqual(_scored(view, told, None, (told,)), ("baseline", 40))          # 预知 says what it is worth

    def test_a_skill_of_the_wild_kingdom_is_worth_what_it_says_only_where_it_wants_to_be_taken(self):
        engine, _ = seated("caocao", [])
        view = set_players(seat(engine.observation_for("P1")), P1={"hp": 4, "hand_count": 0})
        feint = GameAction("skill:yanggong:AI1", "佯攻", ActionIntent("P1", skill_id="yanggong", target_ids=("AI1",)))
        self.assertEqual(_scored(view, feint, None, (feint,)), ("baseline", 0))          # 佯攻 wants three cards in the hand
        self.assertEqual(_scored(set_players(view, P1={"hand_count": 3}), feint, None, (feint,)), ("baseline", 70))

    def test_the_tactical_terms_are_not_added_to_the_skills_of_the_standard_heroes(self):
        # 仁德 to a seat on the computer's side would have had five of the middle computer's tactical terms on the
        # score of the simple computer, as a skill's action did before 2026-12-16: a skill has its own value now
        view, _ids = RendeTests().wounded([("borrow_sword", None), ("lightning", None), ("shan", None), ("sha", None)])
        ask = lent("rende", "AI1", choice="choose")
        for level in (Difficulty.SIMPLE, Difficulty.MEDIUM):
            policy = StrategicAI(difficulty=level, personality=make_personality_profile("liubei", 3))
            beliefs = infer_public_identities(view) if level is not Difficulty.SIMPLE else role_priors(view)
            policy.choose_action(view, (ask,))
            with self.subTest(level=level.value):
                self.assertEqual(policy.decisions[-1].ranked_actions,
                                 (("skill:rende:AI1", skill_score(view, ask, beliefs) + _personality_adjustment(view, ask, beliefs, policy.personality.active)),))


class LijianByBeliefTests(unittest.TestCase):
    ROLES = ("rebel", "lord", "loyalist", "rebel", "turncoat")
    """The computer is a rebel here; the lord, a loyalist, a fellow rebel and a turncoat are the other seats."""

    def table(self, public: bool):
        engine, (card,) = seated("diaochan", [("borrow_sword", None)], mode="five_player_identity", roles=self.ROLES, public=public)
        return seat(engine.observation_for("P1")), card

    def test_a_rebel_s_lijian_names_the_lord_and_never_a_seat_known_to_be_a_fellow_rebel(self):
        view, card = self.table(public=True)
        self.assertEqual([skill_score(view, lent("lijian", "AI1", who, cards=[card])) for who in ("AI2", "AI3", "AI4")],
                         [38, DECLINED, 38])              # the lord and the loyalist; the lord and the turncoat; never the lord and the fellow rebel

    def test_where_the_other_seats_are_hidden_the_rebel_goes_by_the_roles_that_are_left(self):
        # a hidden seat is a loyalist, a rebel or the turncoat, one in three each: a fellow rebel one time in three,
        # and the rebels set no duel it may take (since 2026-12-29; until that day the third of a damage expected was
        # worth 29) -- one the rebels are sure is no fellow of theirs (it struck a seat that is one of theirs) is
        view, card = self.table(public=False)
        self.assertEqual([skill_score(view, lent("lijian", "AI1", who, cards=[card])) for who in ("AI2", "AI3", "AI4")], [DECLINED] * 3)
        self.assertEqual([skill_score(view, lent("lijian", who, other, cards=[card])) for who, other in (("AI2", "AI3"), ("AI3", "AI4"))],
                         [DECLINED, DECLINED])
        sure = {**role_priors(view), "P1": {"rebel": 1.0}, "AI1": {"lord": 1.0}, "AI4": {"rebel": 0.0, "loyalist": 0.5, "turncoat": 0.5}}
        self.assertEqual(skill_score(view, lent("lijian", "AI1", "AI4", cards=[card]), sure), 38)


if __name__ == "__main__":
    unittest.main()
