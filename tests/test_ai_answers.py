"""How the computer answers the prompts that are not a skill's question (``engine/ai_answers.py``): 无懈可击, 救援,
the calls of the lord, the questions of the equipment cards and of 反馈, 裸衣, the two questions of the 火攻.

The values here are what a probe printed in these scenes (the probe is not a test run: the module was run with its
assertions made soft and what it printed was copied here).  What is pinned is what each rule answers and why, and that
the three difficulties answer by one rule -- never that the numbers are the best there are: whether the computer plays
better is the arena's to say (``tools/ai_arena.py``)."""
from __future__ import annotations

import unittest
from dataclasses import replace

from pokeshark.engine import ai_answers
from pokeshark.engine.actions import ActionIntent, ChoiceOption, DecisionRequest
from pokeshark.engine.ai_answers import answer as by_rule
from pokeshark.engine.ai_cards import card_score
from pokeshark.engine.ai_view import judgment_kinds
from pokeshark.engine.observation import PublicActionRecord, Visibility, make_observation
from tests.test_ai_cards import believes, card_of, five, play, scene, set_players
from tests.test_ai_wild import five_wild
from tests.test_ai_skills import answer, asked, hero, option, policies, seated, seat
from tests.test_stage2_rules import make_engine, put_equipment, put_hand, set_hero, submit

PASS = "what_the_trick_does_there_is_not_worth_a_negate"
NOT_MINE = "the_seat_the_card_would_do_good_to_is_not_on_the_computer_s_side"
NOT_TO_BE_HURT = "the_seat_the_card_would_hurt_may_not_be_hurt"
NEGATES = "negates_what_is_worth_more_than_the_card_kept"
RESTORES = "restores_what_is_worth_more_than_the_card_kept"


def window(target: str, kind: str, card: str, cancelled: bool = False) -> object:
    """A window of 无懈可击 on ``target`` for a trick of ``kind``, the computer holding ``card``."""
    return asked("nullification", option("pass", "pass"), option(f"negate:{card}", "negate", card),
                 target_id=target, trick_kind_id=kind, cancelled=cancelled, trick_card_id=None)


def struck(view, target: str, actor: str = "P1"):
    """The view as it is while the 杀 ``actor`` aimed at ``target`` is being resolved."""
    return replace(view, public_actions=(*view.public_actions, PublicActionRecord(view.turn_number, actor, "sha", (target,))))


def forced(view, target: str, actor: str):
    """The view as it is while the 杀 that ``actor``'s 借刀杀人 forced out of the computer at ``target`` is asked for or
    resolved: the trick's record is the last one seen, and the 杀 leaves none of its own."""
    return replace(view, public_actions=(*view.public_actions, PublicActionRecord(view.turn_number, actor, "borrow_sword", (view.viewer_id, target))))


FIVE = ("lord", "loyalist", "rebel", "rebel", "turncoat")
"""The seats of the five-player scenes here: the computer is the lord, AI1 its loyalist, AI2 and AI3 rebels, AI4 the
turncoat, every identity shown."""


class NullificationTests(unittest.TestCase):
    """无懈可击 is spent where what the trick does on that seat is worth more to the computer's side than the card kept
    (8): until 2026-12-16 the simple computer answered only for a seat whose identity was public, and only four kinds
    of tricks that hurt -- a 顺手牵羊, a 万箭齐发 or a 闪电 on itself went by."""

    def setUp(self):
        self.engine, (self.negate, self.sha) = seated("caocao", [("negate", None), ("sha", None)])
        self.view = self.engine.observation_for("P1")

    def test_a_trick_that_takes_more_than_the_card_off_the_computer_is_answered_and_one_that_takes_less_is_not(self):
        me, card = "P1", self.negate
        self.assertEqual(answer(self.view, window(me, "steal", card)), (f"negate:{card}", NEGATES))          # a card not seen and one more for the taker: 10
        self.assertEqual(answer(self.view, window(me, "dismantle", card)), ("pass", PASS))                    # a card not seen: 6
        self.assertEqual(answer(self.view, window(me, "indulgence", card)), (f"negate:{card}", NEGATES))      # the turn and two skills: 28
        self.assertEqual(answer(self.view, window(me, "arrows", card)), (f"negate:{card}", NEGATES))          # 26 by the chance of no 闪 in two cards
        self.assertEqual(answer(self.view, window(me, "borrow_sword", card)), (f"negate:{card}", NEGATES))
        self.assertEqual(answer(self.view, window(me, "lightning", card)), (f"negate:{card}", NEGATES))       # three vigour in 25 of the rules' 160 (2026-12-24): 12
        one_left = set_players(self.view, P1={"hp": 1})
        self.assertEqual(answer(one_left, window(me, "lightning", card)), (f"negate:{card}", NEGATES))        # the seat's life rides on it: 26

    def test_what_a_duel_a_barbarians_or_an_arrows_takes_is_weighed_by_the_cards_the_seat_holds(self):
        me, card = "P1", self.negate
        self.assertEqual(answer(self.view, window(me, "duel", card)), (f"negate:{card}", NEGATES))            # two cards: it runs out first in 6 of 10
        self.assertEqual(answer(self.view, window(me, "barbarians", card)), (f"negate:{card}", NEGATES))      # 26 by the chance of no 杀 in two cards
        four = set_players(seat(self.view), P1={"hand_count": 4})
        self.assertEqual((answer(four, window(me, "barbarians", card)), answer(four, window(me, "duel", card))),
                         (("pass", PASS), (f"negate:{card}", NEGATES)))                                         # 7 against four cards; the duel still 12

    def test_what_a_trick_is_worth_is_weighed_by_how_firmly_the_seat_is_believed_on_the_computer_s_side_and_by_the_cards_it_holds(self):
        engine = five("guojia", ("lord", "loyalist", "rebel", "rebel", "turncoat"), public=False)
        card = put_hand(engine, "P1", "negate")
        view = engine.observation_for("P1")

        def believed(hand: int, side: float, **changes):
            """The view with the hidden seat AI2 holding ``hand`` cards and believed on the computer's side by ``side``."""
            return set_players(seat(view), AI2={"hand_count": hand, "equipment_card_ids": (), **changes}), {"AI2": {"loyalist": side, "rebel": 1 - side}}

        seen, mostly, just_over = 0.75, 0.7, 0.66
        place, beliefs = believed(1, seen)
        self.assertEqual(by_rule(place, window("AI2", "duel", card), beliefs), (f"negate:{card}", NEGATES))       # 13 by 0.5: one card to answer the duel with
        place, beliefs = believed(2, seen)
        self.assertEqual(by_rule(place, window("AI2", "duel", card), beliefs), ("pass", PASS))                    # 7.8 with two: it runs out first more often than not
        place, beliefs = believed(1, seen)
        self.assertEqual(by_rule(place, window("AI2", "arrows", card), beliefs), (f"negate:{card}", NEGATES))     # 11.2 by the chance of no 闪 in one card
        place, beliefs = believed(4, seen)
        self.assertEqual(by_rule(place, window("AI2", "arrows", card), beliefs), ("pass", PASS))                  # 7.2 in four
        place, beliefs = believed(1, mostly)
        self.assertEqual(by_rule(place, window("AI2", "indulgence", card), beliefs), (f"negate:{card}", NEGATES))  # its turn and its skill's: 26 by 0.4
        place, beliefs = believed(1, just_over)
        self.assertEqual(by_rule(place, window("AI2", "indulgence", card), beliefs), (f"negate:{card}", NEGATES))  # 8.3
        place, beliefs = believed(1, just_over, skills=())
        self.assertEqual(by_rule(place, window("AI2", "indulgence", card), beliefs), ("pass", PASS))              # the turn alone: 7.7
        place, beliefs = believed(4, 0.64)
        self.assertEqual(by_rule(place, window("AI2", "indulgence", card), beliefs), (f"negate:{card}", NEGATES))  # four cards in the hand make the turn worth more: 8.4
        place, beliefs = believed(3, 0.64)
        self.assertEqual(by_rule(place, window("AI2", "indulgence", card), beliefs), ("pass", PASS))              # 7.3
        place, beliefs = believed(0, 1.0)
        self.assertEqual(by_rule(place, window("AI2", "steal", card), beliefs), ("pass", PASS))                   # nothing to take: 4 for the taker
        place, beliefs = believed(1, seen, hp=1)
        self.assertEqual(by_rule(place, window("AI2", "lightning", card), beliefs), (f"negate:{card}", NEGATES))   # its last vigour in 25 of 160 (2026-12-24): 13.1
        place, beliefs = believed(1, 1.0, hp=1)
        self.assertEqual(by_rule(place, window("AI2", "lightning", card), beliefs), (f"negate:{card}", NEGATES))   # 26.3

    def test_the_negate_worth_the_least_kept_goes_and_one_lent_by_a_skill_is_worth_a_card_not_seen(self):
        lent = ChoiceOption("negate:wild", "a skill lends it", "negate", None)                 # as a skill of the wild kingdom offers it: no card of its own
        request = asked("nullification", option("pass", "pass"), option(f"negate:{self.negate}", "negate", self.negate), lent,
                        target_id="P1", trick_kind_id="steal", cancelled=False, trick_card_id=None)
        self.assertEqual(answer(self.view, request), ("negate:wild", NEGATES))                 # 6 kept against the 8 of the card itself
        engine = five("guojia", ("lord", "loyalist", "rebel", "rebel", "turncoat"), public=False)
        view = engine.observation_for("P1")
        beliefs = {"AI2": {"loyalist": 0.7, "rebel": 0.3}}
        duel = asked("nullification", option("pass", "pass"), lent, target_id="AI2", trick_kind_id="duel", cancelled=False, trick_card_id=None)
        self.assertEqual(by_rule(set_players(seat(view), AI2={"hand_count": 2}), duel, beliefs), ("negate:wild", NEGATES))    # 6.2: worth a card not seen
        self.assertEqual(by_rule(set_players(seat(view), AI2={"hand_count": 3}), duel, beliefs), ("pass", PASS))              # 4.7: worth nothing to keep

    def test_what_there_is_to_break_or_take_is_what_the_seat_has_lie_open(self):
        me, card = "P1", self.negate
        put_equipment(self.engine, "P1", "bagua_formation")
        view = self.engine.observation_for("P1")
        self.assertEqual(answer(view, window(me, "dismantle", card)), (f"negate:{card}", NEGATES))           # the armour: 30
        enemy = seat(view, AI1={"hand_count": 1})
        empty = set_players(enemy, AI1={"hand_count": 0})
        self.assertEqual(answer(empty, window("AI1", "dismantle", card, cancelled=True)), ("pass", PASS))     # nothing to take: restoring it is worth nothing

    def test_a_trick_that_does_good_is_answered_for_a_seat_against_the_computer_and_brought_back_for_one_on_its_side(self):
        me, card = "P1", self.negate
        self.assertEqual(answer(self.view, window(me, "draw_two", card)), ("pass", PASS))                     # it is the computer's own
        self.assertEqual(answer(self.view, window("AI1", "draw_two", card)), (f"negate:{card}", NEGATES))     # two cards not seen: 12
        self.assertEqual(answer(self.view, window("AI1", "harvest", card)), ("pass", PASS))                   # one card and a choice: 8, as much as the one spent
        self.assertEqual(answer(self.view, window("AI1", "peach_garden", card)), ("pass", PASS))              # the seat is whole
        self.assertEqual(answer(seat(self.view, AI1={"hp": 2}), window("AI1", "peach_garden", card)), (f"negate:{card}", NEGATES))
        # answered already: the card brings back what is worth more than it on the computer's side, and does not bring
        # back what hurts it
        self.assertEqual(answer(self.view, window(me, "draw_two", card, cancelled=True)), (f"negate:{card}", RESTORES))
        # (since 2026-12-29 the gate comes first: no 无懈可击 does good to a seat not on the computer's side, and
        # none hurts a seat the computer may not hurt -- ``ai_beliefs.may_help`` and ``is_against``)
        self.assertEqual(answer(self.view, window(me, "steal", card, cancelled=True)), ("pass", PASS))
        self.assertEqual(answer(self.view, window("AI1", "steal", card, cancelled=True)), (f"negate:{card}", RESTORES))
        self.assertEqual(answer(self.view, window("AI1", "draw_two", card, cancelled=True)), ("pass", NOT_MINE))

    def test_every_difficulty_answers_by_the_one_rule_and_a_seat_half_on_each_side_is_worth_no_card(self):
        engine = five("sunquan", ("lord", "loyalist", "rebel", "rebel", "turncoat"), public=False)
        (card,) = [put_hand(engine, "P1", "negate")]
        view = seat(engine.observation_for("P1"), AI1={"identity": "loyalist", "hand_count": 2},
                    AI2={"identity": "rebel", "hand_count": 2})
        for name, policy in policies("sunquan").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(view, window("AI1", "steal", card), policy), (f"negate:{card}", NEGATES))     # the loyalist, whose identity is shown
                self.assertEqual(answer(view, window("AI2", "steal", card), policy), ("pass", NOT_MINE))          # a rebel
        hidden = seat(engine.observation_for("P1"), AI3={"hand_count": 2})
        self.assertEqual(answer(hidden, window("AI3", "steal", card)), ("pass", NOT_MINE))                     # one seat in three on its side
        self.assertIsNone(by_rule(view, asked("nullification", option("pass", "pass"), target_id="AI1", trick_kind_id="steal")))


class RescueTests(unittest.TestCase):
    """A dying seat is brought back with a 桃 where it is the computer or more likely on its side than against it; the
    桃 of the hand before a card 急救 lends; nothing for a seat against it."""

    def setUp(self):
        self.engine = five("guojia", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        self.peach = put_hand(self.engine, "P1", "tao")
        self.red = put_hand(self.engine, "P1", "sha", suit="hearts")

    def dying(self, target: str, *cards: str, lent=()):
        return asked("rescue", option("pass", "pass"), *(option(f"peach:{card}", "peach", card) for card in cards),
                     *(option(f"jijiu:{card}", "peach", card) for card in lent), target_id=target)

    def test_the_computer_saves_itself_and_the_lord_it_is_a_loyalist_of_and_nobody_against_it(self):
        view = self.engine.observation_for("P1")
        self.assertEqual(answer(view, self.dying("P1", self.peach)), (f"peach:{self.peach}", "a_peach_for_itself"))
        for name, policy in policies("guojia").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(view, self.dying("AI1", self.peach), policy), (f"peach:{self.peach}", "a_peach_for_a_seat_on_the_computer_s_side"))
                self.assertEqual(answer(view, self.dying("AI2", self.peach), policy), ("pass", "the_dying_seat_is_not_on_the_computer_s_side"))

    def test_a_seat_believed_half_on_each_side_is_left_to_die(self):
        view = self.engine.observation_for("P1")
        request = self.dying("AI2", self.peach)
        self.assertEqual(by_rule(view, request, {"AI2": {"loyalist": 0.5, "rebel": 0.5}}), ("pass", "the_dying_seat_is_not_on_the_computer_s_side"))

    def test_the_simple_computer_reads_that_a_seat_struck_the_lord_and_the_others_also_whom_it_helped(self):
        engine = five("guojia", ("rebel", "lord", "rebel", "rebel", "turncoat"), public=False)
        peach = put_hand(engine, "P1", "tao")
        view = engine.observation_for("P1")
        lord = next(player.player_id for player in engine.state.players if player.identity == "lord")
        record = lambda *done: replace(view, public_actions=(*view.public_actions, *(
            PublicActionRecord(view.turn_number, actor, kind, targets) for actor, kind, targets in done)))
        struck, helped = record(("AI4", "sha", (lord,))), record(("AI3", "sha", (lord,)), ("AI4", "rende", ("AI3",)))
        dying = asked("rescue", option("pass", "pass"), option(f"peach:{peach}", "peach", peach), target_id="AI4")
        passed, saved = ("pass", "the_dying_seat_is_not_on_the_computer_s_side"), (f"peach:{peach}", "a_peach_for_a_seat_on_the_computer_s_side")
        # it struck the lord: on the rebel's side to every computer, the simple one too, which reads that one kind
        # (until #31 it read nothing of it: one hidden seat in three is the other rebel)
        self.assertEqual(answer(struck, dying), saved)
        for name, policy in policies("guojia").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(struck, dying, policy), saved)
        # it gave cards to a seat that had struck the lord: read by the middle and the hard computer alone
        self.assertEqual(answer(helped, dying), passed)
        for name, policy in policies("guojia").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(helped, dying, policy), passed if name in {"baseline", "simple"} else saved)

    def test_a_peach_of_the_hand_is_played_before_a_card_that_jijiu_lends_and_then_the_one_worth_the_least_kept(self):
        engine = five("huatuo", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        peach, red, other = put_hand(engine, "P1", "tao"), put_hand(engine, "P1", "sha", suit="hearts"), put_hand(engine, "P1", "shan", suit="diamonds")
        view = engine.observation_for("P1")
        self.assertEqual(answer(view, self.dying("AI1", peach, lent=(other, red))), (f"peach:{peach}", "a_peach_for_a_seat_on_the_computer_s_side"))
        self.assertEqual(answer(view, self.dying("AI1", lent=(other, red))), (f"jijiu:{red}", "a_card_lent_as_a_peach_for_a_seat_on_the_computer_s_side"))      # the 杀 goes, the 闪 kept
        self.assertEqual(answer(view, self.dying("P1", lent=(red,))), (f"jijiu:{red}", "a_card_lent_as_a_peach_for_itself"))
        one, other = put_hand(engine, "P1", "tao"), put_hand(engine, "P1", "tao")
        self.assertEqual(answer(engine.observation_for("P1"), self.dying("AI1", one, other)),
                         (f"peach:{min(one, other)}", "a_peach_for_a_seat_on_the_computer_s_side"))      # of two worth the same, the first by its id
        kill = put_hand(engine, "P1", "sha", suit="hearts")
        horse = put_equipment(engine, "P1", "chitu")                                                  # red too: 急救 may spend what the computer wears
        self.assertEqual(answer(engine.observation_for("P1"), self.dying("AI1", lent=(horse, kill))),
                         (f"jijiu:{horse}", "a_card_lent_as_a_peach_for_a_seat_on_the_computer_s_side"))  # the two worth the same kept (the hand holds two 杀): the 军争 deck's id order puts the horse first


class CallTests(unittest.TestCase):
    """护驾 and 激将: a hero of the kingdom answers the lord where the lord is on its side, with the card worth the
    least kept; a rebel of 魏 or of 蜀 passes (until 2026-12-16 every seat answered, whatever it was)."""

    def test_a_hero_of_wei_gives_the_lord_a_flash_only_where_the_lord_is_on_its_side(self):
        engine = five("zhenji", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        flash = put_hand(engine, "P1", "shan")
        lord = next(player.player_id for player in engine.state.players if player.identity == "lord")
        request = asked("hujia", option("pass", "pass"), option(f"flash:{flash}", "flash", flash), target_id=lord)
        self.assertEqual(answer(engine.observation_for("P1"), request), (f"flash:{flash}", "a_flash_for_the_lord_on_the_computer_s_side"))
        for name, policy in policies("zhenji").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(engine.observation_for("P1"), request, policy), (f"flash:{flash}", "a_flash_for_the_lord_on_the_computer_s_side"))
        engine = five("guojia", ("rebel", "lord", "loyalist", "rebel", "turncoat"), public=True)
        flash = put_hand(engine, "P1", "shan")
        request = asked("hujia", option("pass", "pass"), option(f"flash:{flash}", "flash", flash), target_id="AI1")
        self.assertEqual(answer(engine.observation_for("P1"), request), ("pass", "the_lord_is_not_on_the_computer_s_side"))
        engine = five("zhenji", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        one, other = put_hand(engine, "P1", "shan"), put_hand(engine, "P1", "shan")
        lord = next(player.player_id for player in engine.state.players if player.identity == "lord")
        self.assertEqual(answer(engine.observation_for("P1"), asked("hujia", option("pass", "pass"), option(f"flash:{other}", "flash", other),
                                                                   option(f"flash:{one}", "flash", one), target_id=lord)),
                         (f"flash:{min(one, other)}", "a_flash_for_the_lord_on_the_computer_s_side"))    # of two worth the same, the first by its id

    def test_a_hero_of_shu_gives_the_lord_the_kill_worth_the_least_kept_and_nothing_where_it_is_a_rebel(self):
        engine = five("guanyu", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        one, other, peach = put_hand(engine, "P1", "sha"), put_hand(engine, "P1", "sha"), put_hand(engine, "P1", "tao")
        request = asked("jijiang", option("pass", "pass"), option("provide:card:card:x1", "kill", ("card", one)),
                        option("provide:wusheng:card:x3", "kill", ("wusheng", peach)), option("provide:card:card:x2", "kill", ("card", other)),
                        target_id="AI2")
        view = engine.observation_for("P1")
        self.assertEqual(answer(view, request), (f"provide:card:card:x{'1' if one < other else '2'}", "the_kill_worth_the_least_kept_for_the_lord_on_the_computer_s_side"))
        self.assertEqual(answer(view, asked("jijiang", option("pass", "pass"), option("provide:wusheng:card:x3", "kill", ("wusheng", peach)), target_id="AI2")),
                         ("provide:wusheng:card:x3", "the_kill_worth_the_least_kept_for_the_lord_on_the_computer_s_side"))   # a 桃 lent by 武圣: worth what it would be kept, still given for want of a 杀
        engine = five("guanyu", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)         # 关羽: 武圣 lends a red card
        kill, garden = put_hand(engine, "P1", "sha"), put_hand(engine, "P1", "peach_garden", suit="hearts")
        request = asked("jijiang", option("pass", "pass"), option(f"provide:card:card:{kill[-2:]}", "kill", ("card", kill)),
                        option(f"provide:wusheng:card:{garden[-2:]}", "kill", ("wusheng", garden)), target_id="AI2")
        self.assertEqual(answer(engine.observation_for("P1"), request),
                         (f"provide:wusheng:card:{garden[-2:]}", "the_kill_worth_the_least_kept_for_the_lord_on_the_computer_s_side"))  # a 桃园 kept is worth less than a 杀
        engine = five("guanyu", ("rebel", "lord", "loyalist", "rebel", "turncoat"), public=True)
        one = put_hand(engine, "P1", "sha")
        self.assertEqual(answer(engine.observation_for("P1"), asked("jijiang", option("pass", "pass"), option("provide:card:card:x1", "kill", ("card", one)), target_id="AI2")),
                         ("pass", "the_lord_is_not_on_the_computer_s_side"))


class FreeTriggerTests(unittest.TestCase):
    """A trigger that costs nothing is set off, whichever difficulty sits there (until 2026-12-16 the same list of
    kinds, with 裸衣 and 寒冰剑 among them: both can cost more than they give, and are asked of ``ai_answers`` first)."""

    def test_what_costs_nothing_is_taken(self):
        engine, (flash,) = seated("caocao", [("shan", None)])
        view = engine.observation_for("P1")
        for kind in ("yingzi", "lianying", "xiaoji", "guanxing", "luoshen", "tieji", "double_swords", "biyue", "qingnang"):
            with self.subTest(kind=kind):
                self.assertEqual(answer(view, asked(kind, option("pass", "pass"), option("yes", "yes"))), ("yes", "use_optional_skill"))
                self.assertEqual(answer(view, asked(kind, option("pass", "pass"), option("yes", "yes")), policies("caocao")["hard"]),
                                 ("yes", "use_optional_skill"))


class BorrowedSwordTests(unittest.TestCase):
    """借刀杀人 has the computer aim a 杀 at a seat the user of the trick named.  Where that seat is on the computer's
    side the 杀 is kept and the weapon goes to the user (until 2026-12-16 the 杀 was always played: a loyalist killed
    its lord)."""

    def request(self, kill: str, target: str) -> DecisionRequest:
        return asked("duel_kill", option("pass", "pass"), option(f"kill:{kill}", "kill", kill), target_id=target)

    def test_the_computer_refuses_the_kill_at_its_lord_and_at_its_partner_and_aims_it_where_the_seat_is_against_it(self):
        engine = five("caocao", ("loyalist", "lord", "rebel", "rebel", "turncoat"), public=True)
        kill = put_hand(engine, "P1", "sha")
        put_equipment(engine, "P1", "qinggang_sword")
        lord = forced(engine.observation_for("P1"), "AI1", "AI2")
        self.assertEqual(answer(lord, self.request(kill, "AI1")), ("pass", "refuses_the_kill_a_borrowed_sword_asks_at_a_seat_on_its_own_side"))
        for name, policy in policies("caocao").items():
            with self.subTest(difficulty=name):
                self.assertEqual(answer(lord, self.request(kill, "AI1"), policy), ("pass", "refuses_the_kill_a_borrowed_sword_asks_at_a_seat_on_its_own_side"))
        rebel = forced(engine.observation_for("P1"), "AI3", "AI2")
        self.assertIsNone(by_rule(rebel, self.request(kill, "AI3")))
        somebody_s = replace(engine.observation_for("P1"), public_actions=(
            *engine.observation_for("P1").public_actions, PublicActionRecord(1, "AI2", "borrow_sword", ("AI3", "AI1"))))
        self.assertIsNone(by_rule(somebody_s, self.request(kill, "AI1")))         # a 借刀杀人 that names other seats: the computer's 杀 is not forced
        elsewhere = forced(engine.observation_for("P1"), "AI1", "AI2")
        self.assertIsNone(by_rule(elsewhere, self.request(kill, "AI3")))          # the request names another seat than the trick does
        self.assertEqual(answer(rebel, self.request(kill, "AI3")), (f"kill:{kill}", "prefer_kill"))
        duel = struck(engine.observation_for("P1"), "AI1", actor="AI1")
        self.assertIsNone(by_rule(duel, self.request(kill, "AI1")))        # a 决斗 against the lord is not its to refuse
        engine = scene("two_heroes", "caocao")                  # the person's seat against two of the computer's: partners
        kill = put_hand(engine, "AI2", "sha")
        self.assertEqual(answer(forced(engine.observation_for("AI2"), "AI1", "P1"), self.request(kill, "AI1")),
                         ("pass", "refuses_the_kill_a_borrowed_sword_asks_at_a_seat_on_its_own_side"))


class FrostSwordTests(unittest.TestCase):
    """寒冰剑 turns the damage of a 杀 into two cards of the seat: taken where the two are worth more than the damage,
    never where the damage would be the seat's last vigour (until 2026-12-16 always)."""

    def setUp(self):
        self.engine, (self.sha,) = seated("zhangfei", [("sha", None)])
        put_equipment(self.engine, "P1", "frost_sword")
        self.request = asked("frost_sword", option("yes", "yes"), option("pass", "pass"))
        self.view = struck(self.engine.observation_for("P1"), "AI1")

    def worn(self, *kinds: str, **changes):
        return set_players(self.view, AI1={"equipment_card_ids": tuple(card_of(kind) for kind in kinds), **changes})

    def test_the_cards_are_taken_where_they_are_worth_more_than_the_damage(self):
        self.assertEqual(answer(self.worn("bagua_formation", hand_count=1), self.request), ("yes", "two_cards_are_worth_more_than_the_damage"))
        self.assertEqual(answer(self.worn("zixing", hand_count=1), self.request), ("pass", "the_damage_is_worth_more_than_two_cards"))
        self.assertEqual(answer(self.worn(hand_count=1), self.request), ("pass", "the_damage_is_worth_more_than_two_cards"))
        self.assertEqual(answer(self.worn("bagua_formation", hand_count=1, hp=1), self.request), ("pass", "the_damage_is_worth_more_than_two_cards"))
        self.assertEqual(answer(self.worn("bagua_formation", hand_count=1, hp=2), self.request), ("yes", "two_cards_are_worth_more_than_the_damage"))   # its last vigour alone is worth the seat
        self.assertEqual(answer(self.worn("jueying", hand_count=1), self.request), ("yes", "two_cards_are_worth_more_than_the_damage"))
        self.assertEqual(answer(self.worn("jueying", hand_count=0), self.request), ("pass", "the_damage_is_worth_more_than_two_cards"))   # the horse alone: 24

    def test_what_would_be_taken_back_by_its_skills_is_taken_off_the_damage(self):
        engine, (sha,) = seated("zhangfei", [("sha", None)])
        put_equipment(engine, "P1", "frost_sword")
        view = hero(struck(engine.observation_for("P1"), "AI1"), "AI1", "xiahoudun")      # 刚烈: 12
        self.assertEqual(answer(set_players(view, AI1={"equipment_card_ids": (card_of("jueying"),), "hand_count": 0}), self.request),
                         ("yes", "two_cards_are_worth_more_than_the_damage"))                    # 24 against 14
        self.assertEqual(answer(set_players(view, AI1={"equipment_card_ids": (card_of("zixing"),), "hand_count": 1}), self.request),
                         ("pass", "the_damage_is_worth_more_than_two_cards"))                   # 14 against 14

    def test_where_the_seat_is_not_told_the_sword_is_taken_as_it_was(self):
        view = self.engine.observation_for("P1")
        self.assertIsNone(by_rule(view, self.request))
        self.assertEqual(answer(view, self.request), ("yes", "use_optional_skill"))
        another_s = replace(view, public_actions=(*view.public_actions, PublicActionRecord(view.turn_number, "AI1", "sha", ("P1",))))
        self.assertIsNone(by_rule(another_s, self.request))        # the last play seen is not the computer's own 杀
        self.assertEqual(answer(another_s, self.request), ("yes", "use_optional_skill"))
        engine, (sha,) = seated("zhangfei", [("sha", None)], mode="five_player_identity", roles=FIVE)
        put_equipment(engine, "P1", "frost_sword")
        table = engine.observation_for("P1")
        at_two = replace(table, public_actions=(*table.public_actions, PublicActionRecord(table.turn_number, "P1", "sha", ("AI2", "AI3"))))
        self.assertIsNone(by_rule(at_two, self.request))           # a 杀 at two seats (方天画戟): which one is not told
        self.assertIsNotNone(by_rule(struck(table, "AI2"), self.request))
        somebody_s = replace(view, public_actions=(*view.public_actions, PublicActionRecord(view.turn_number, "AI3", "borrow_sword", ("AI2", "AI1"))))
        self.assertIsNone(by_rule(somebody_s, self.request))       # a 借刀杀人 that names other seats

    def test_the_seat_is_read_off_the_trick_that_forced_the_kill_and_a_seat_on_the_computer_s_side_loses_the_less(self):
        engine, (sha,) = seated("zhangfei", [("sha", None)], mode="five_player_identity", roles=FIVE)
        put_equipment(engine, "P1", "frost_sword")
        view = engine.observation_for("P1")
        rebel = set_players(forced(view, "AI2", "AI3"), AI2={"equipment_card_ids": (card_of("bagua_formation"),), "hand_count": 1})
        self.assertEqual(answer(rebel, self.request), ("yes", "two_cards_are_worth_more_than_the_damage"))          # 36 against 26
        lord_s_side = set_players(forced(view, "AI1", "AI3"), AI1={"equipment_card_ids": (card_of("bagua_formation"),), "hand_count": 1})
        self.assertEqual(answer(lord_s_side, self.request), ("pass", "two_cards_would_cost_the_seat_more_than_the_damage"))
        self.assertEqual(answer(set_players(lord_s_side, AI1={"equipment_card_ids": (), "hand_count": 1}), self.request),
                         ("yes", "two_cards_cost_the_seat_less_than_the_damage"))                                 # 6 against 26
        turned = replace(struck(view, "AI2"), public_actions=(*struck(view, "AI2").public_actions,
                                                              PublicActionRecord(view.turn_number, "P1", "retarget", ("AI1",))))
        self.assertEqual(answer(set_players(turned, AI1={"equipment_card_ids": (card_of("bagua_formation"),), "hand_count": 1}), self.request),
                         ("pass", "two_cards_would_cost_the_seat_more_than_the_damage"))                            # 流离 turned it on the loyalist

    def test_the_equipment_goes_before_a_card_of_the_hand_and_the_best_piece_first(self):
        worn = self.worn("axe", "kirin_bow", hand_count=2)
        area = asked("card_choice_area", option("hand", "hand"), option("equipment", "equipment"), option("judgment", "judgment"), target_id="AI1")
        self.assertEqual(answer(worn, area), ("equipment", "the_equipment_is_worth_more_than_a_card_not_seen"))
        self.assertEqual(answer(self.worn("zixing", hand_count=2), area), ("equipment", "the_equipment_is_worth_more_than_a_card_not_seen"))
        only = asked("card_choice_area", option("judgment", "judgment"), option("hand", "hand"), target_id="AI1")
        self.assertEqual(answer(self.worn(hand_count=2), only), ("hand", "a_card_of_the_hand"))    # a card of the judgement area is not the sword's to take
        cards = asked("card_choice_visible_card", option(f"card:{card_of('kirin_bow')}", "card", card_of("kirin_bow")),
                      option(f"card:{card_of('axe')}", "card", card_of("axe")), target_id="AI1")
        self.assertEqual(answer(worn, cards), (f"card:{card_of('axe')}", "the_card_worth_most_to_the_seat_wearing_it"))


class EquipmentTests(unittest.TestCase):
    """The other questions of the equipment cards."""

    def test_the_seat_the_two_swords_name_throws_a_spare_card_away_or_else_lets_the_attacker_draw(self):
        engine, (one, other, flash) = seated("caocao", [("sha", None), ("sha", None), ("shan", None)])
        view = engine.observation_for("P1")
        request = asked("double_swords_target", option("draw", "draw"), *(option(f"discard:{card}", "discard", card) for card in (one, other, flash)))
        self.assertEqual(answer(view, request), (f"discard:{min(one, other)}", "a_spare_card_costs_less_than_the_card_the_attacker_would_draw"))
        engine, (flash,) = seated("caocao", [("shan", None)])
        self.assertEqual(answer(engine.observation_for("P1"), asked("double_swords_target", option("draw", "draw"), option(f"discard:{flash}", "discard", flash))),
                         ("draw", "no_card_is_worth_less_than_the_card_the_attacker_would_draw"))
        for kind in ("sha", "dismantle"):                   # worth just what the card the attacker would draw is: kept
            engine, (card,) = seated("caocao", [(kind, None)])
            self.assertEqual(answer(engine.observation_for("P1"), asked("double_swords_target", option("draw", "draw"), option(f"discard:{card}", "discard", card))),
                             ("draw", "no_card_is_worth_less_than_the_card_the_attacker_would_draw"))

    def test_the_halberd_adds_the_seats_against_the_computer_that_are_easiest_to_hurt_and_never_one_on_its_side(self):
        engine = five("sunquan", ("lord", "loyalist", "rebel", "rebel", "turncoat"), public=True)
        view = seat(engine.observation_for("P1"))
        request = asked("halberd_targets", option("target:AI3", "target", "AI3"), option("target:AI1", "target", "AI1"),
                        option("target:AI2", "target", "AI2"), option("target:AI4", "target", "AI4"), most=2)
        added = "the_seats_against_the_computer_that_are_easiest_to_hurt"
        # the loyalist is left out, and so is the turncoat while a rebel lives (since 2026-12-29 the lord's side goes
        # for the rebels first): the two rebels, the easier to hurt first
        self.assertEqual(answer(view, request), (("target:AI2", "target:AI3"), added))
        self.assertEqual(answer(set_players(view, AI2={"hand_count": 0}, AI3={"hand_count": 4}, AI4={"hand_count": 2}), request),
                         (("target:AI2", "target:AI3"), added))                                   # by the chance that the seat holds no 闪
        ganglie = set_players(hero(view, "AI2", "xiahoudun"), AI2={"hand_count": 0}, AI3={"hand_count": 2}, AI4={"hand_count": 9})
        self.assertEqual(answer(ganglie, request), (("target:AI3", "target:AI2"), added))         # 刚烈 takes 12 off it: 14 against 19
        dying = set_players(hero(view, "AI3", "sunquan"), AI2={"hand_count": 0}, AI3={"hp": 1, "hand_count": 3}, AI4={"hand_count": 9})
        self.assertEqual(answer(dying, request), (("target:AI3", "target:AI2"), added))           # its last vigour: 36 by 0.64 against 26
        shield = card_of("renwang_shield")
        self.assertEqual(answer(set_players(view, AI2={"hand_count": 4, "equipment_card_ids": (shield,)}, AI3={"hand_count": 4}), request),
                         ("target:AI3", added))                                                   # behind a 仁王盾 a black 杀 does not pass, and the colour is not told
        put_equipment(engine, "P1", "qinggang_sword")
        piercing = set_players(engine.observation_for("P1"), AI2={"hand_count": 4, "equipment_card_ids": (shield,)}, AI3={"hand_count": 4})
        self.assertEqual(answer(piercing, request), (("target:AI2", "target:AI3"), added))        # the 青釭剑 passes any armour: worth the same, the first by its id
        self.assertEqual(answer(set_players(piercing, AI2={"identity": "loyalist", "equipment_card_ids": (shield,), "hand_count": 4},
                                            AI3={"identity": "loyalist", "hand_count": 4}, AI4={"identity": "loyalist", "hand_count": 4}), request),
                         ((), "no_seat_against_the_computer_to_add"))
        half = {"AI1": {"loyalist": 0.5, "rebel": 0.5}, "AI2": {"loyalist": 0.5, "rebel": 0.5},
                "AI3": {"loyalist": 0.5, "rebel": 0.5}, "AI4": {"loyalist": 0.5, "rebel": 0.5}}
        self.assertEqual(by_rule(engine.observation_for("P1"), request, half), ((), "no_seat_against_the_computer_to_add"))   # a seat half on each side is not struck

    def test_the_axe_is_paid_with_the_two_cards_worth_the_least_kept_and_only_where_the_damage_is_worth_more(self):
        def payment(*cards: str) -> DecisionRequest:
            return asked("axe_payment", option("pass", "pass"), *(option(f"discard:{card}", "discard", card) for card in cards), most=2)

        engine, (tao, flash, one, other) = seated("caocao", [("tao", None), ("shan", None), ("sha", None), ("sha", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), payment(tao, flash, one, other)),
                         ((f"discard:{min(one, other)}", f"discard:{max(one, other)}"), "the_damage_is_worth_more_than_the_two_cards"))  # two 杀: 6 against 26
        engine, (tao, flash, third) = seated("caocao", [("tao", None), ("shan", None), ("shan", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), payment(tao, flash, third)),
                         ((f"discard:{min(flash, third)}", f"discard:{max(flash, third)}"), "the_damage_is_worth_more_than_the_two_cards"))  # two 闪: 18 against 26
        engine, (tao, flash, kill) = seated("caocao", [("tao", None), ("shan", None), ("sha", None)])
        request = payment(tao, flash, kill)
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), request), ((f"discard:{kill}", f"discard:{flash}"), "the_damage_is_worth_more_than_the_two_cards"))
        self.assertEqual(answer(hero(struck(engine.observation_for("P1"), "AI1"), "AI1", "xiahoudun"), request),       # 22 against 26; 刚烈 takes 12 off it
                         ("pass", "the_two_cards_are_worth_more_than_the_damage"))                                      # 22 against 14
        self.assertEqual(answer(engine.observation_for("P1"), request),
                         ((f"discard:{kill}", f"discard:{flash}"), "the_two_cards_worth_the_least_kept"))               # the seat is not told
        engine, (tao, flash) = seated("caocao", [("tao", None), ("shan", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), payment(tao, flash)),
                         ("pass", "the_two_cards_are_worth_more_than_the_damage"))                                      # the last 桃 and the last 闪: 39 against 26
        engine, (kill, negate) = seated("caocao", [("sha", None), ("negate", None)])
        self.assertEqual(answer(hero(struck(engine.observation_for("P1"), "AI1"), "AI1", "xiahoudun"), payment(kill, negate)),
                         ("pass", "the_two_cards_are_worth_more_than_the_damage"))                                      # 14 against 14: not worth more
        engine, (one, other, peach) = seated("caocao", [("sha", None), ("sha", None), ("tao", None)])
        put_equipment(engine, "P1", "axe")
        formation = put_equipment(engine, "P1", "bagua_formation")                      # the axe may be paid with a piece the computer wears
        worn = struck(engine.observation_for("P1"), "AI1")
        self.assertEqual(answer(worn, payment(peach, one, other, formation)),
                         ((f"discard:{min(one, other)}", f"discard:{max(one, other)}"), "the_damage_is_worth_more_than_the_two_cards"))
        self.assertEqual(answer(worn, payment(peach, formation)), ("pass", "the_two_cards_are_worth_more_than_the_damage"))  # the armour is worth what it does on: 30

    def test_the_axe_the_blade_and_the_bow_are_not_used_on_a_seat_on_the_computer_s_side(self):
        engine, (tao, flash, kill, other) = seated("zhangfei", [("tao", None), ("shan", None), ("sha", None), ("sha", None)],
                                                   mode="five_player_identity", roles=FIVE)
        put_equipment(engine, "P1", "axe")
        view = engine.observation_for("P1")
        ally = forced(view, "AI1", "AI3")
        axe = asked("axe_payment", option("pass", "pass"), *(option(f"discard:{card}", "discard", card) for card in (tao, flash, kill, other)), most=2)
        self.assertEqual(answer(ally, axe), ("pass", "the_seat_is_on_the_computer_s_side"))
        self.assertEqual(answer(forced(view, "AI2", "AI3"), axe),
                         ((f"discard:{min(kill, other)}", f"discard:{max(kill, other)}"), "the_damage_is_worth_more_than_the_two_cards"))
        blade = asked("qinglong_followup", option("stop", "pass"), option(f"continue:{other}", "continue", other))
        self.assertEqual(answer(ally, blade), ("stop", "the_seat_is_on_the_computer_s_side"))
        self.assertEqual(answer(forced(view, "AI2", "AI3"), blade), (f"continue:{other}", "the_kill_worth_the_least_kept"))
        horse = card_of("jueying")
        bow = asked("kirin_bow", option("pass", "pass"), option(f"mount:{horse}", "mount", horse))
        self.assertEqual(answer(set_players(ally, AI1={"equipment_card_ids": (horse,)}), bow), ("pass", "the_seat_is_on_the_computer_s_side"))
        self.assertEqual(answer(set_players(struck(view, "AI1"), AI1={"equipment_card_ids": (horse,)}), bow), ("pass", "the_seat_is_on_the_computer_s_side"))
        self.assertEqual(answer(set_players(forced(view, "AI2", "AI3"), AI2={"equipment_card_ids": (horse,)}), bow), (f"mount:{horse}", "the_mount_worth_most_to_the_seat_wearing_it"))

    def test_the_blade_takes_the_card_wangpai_lends_where_the_computer_is_low(self):
        """王牌's sole card stands for the 杀 asked for (PENDING 125, 2026-12-24: the ace's card was taken for a
        杀 of the hand, and the blade's window never chose it as the spare).  At two vigour the 桃 goes; at four it
        is worth more kept.  What a probe printed (the round's folder)."""
        engine = five_wild("espeon")
        card = put_hand(engine, "P1", "tao")
        engine._player("P1").hp = 2
        view = struck(engine.observation_for("P1"), "AI3", actor="AI2")
        blade = asked("qinglong_followup", option("stop", "pass"), option(f"continue:{card}", "continue", card))
        self.assertEqual(answer(view, blade), (f"continue:{card}", "a_card_lent_its_kind"))
        engine = five_wild("espeon")
        card = put_hand(engine, "P1", "tao")
        view = struck(engine.observation_for("P1"), "AI3", actor="AI2")
        blade = asked("qinglong_followup", option("stop", "pass"), option(f"continue:{card}", "continue", card))
        self.assertEqual(answer(view, blade), ("stop", "pass_optional_choice"))       # the 桃 is worth more kept: the way out, as the hint says

    def test_the_bolt_is_weighed_by_the_deck_that_is_in_the_game_now(self):
        """PENDING 125 (2026-12-24): the window read the bolt by the upstream's 8 of 108 spades from 2 to 9; the
        deck is the rules' 160 now, 25 of them that.  What a probe printed (the round's folder)."""
        bolt = put_hand(engine := five_wild("caocao"), "AI1", "lightning")
        engine._move(bolt, engine._player("AI1").judgment_zone_id, owner_id="AI1", controller_id="AI1",
                     visibility=Visibility.PUBLIC)
        view = engine.observation_for("P1")
        target = next(player for player in view.players if player.player_id == "AI1")
        self.assertEqual(round(ai_answers._hurt(view, target, "lightning"), 2), 12.19)

    def test_the_blade_goes_on_with_the_kill_worth_the_least_kept_then_what_a_skill_lends_then_two_cards_only_where_they_are_worth_less_than_the_damage(self):
        spear = ChoiceOption("continue:serpent_spear", "丈八蛇矛：两张手牌当【杀】", "continue")        # as the engine offers it: no card of its own

        def blade(*cards: str) -> DecisionRequest:
            return asked("qinglong_followup", option("stop", "pass"), *(option(f"continue:{card}", "continue", card) for card in cards), spear)

        engine, (one, other) = seated("caocao", [("sha", None), ("sha", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), blade(one, other)), (f"continue:{min(one, other)}", "the_kill_worth_the_least_kept"))
        engine, (peach, shield) = seated("guanyu", [("tao", "hearts"), ("dismantle", "spades")])             # 关羽: 武圣 lends the red 桃 alone
        view = struck(engine.observation_for("P1"), "AI1")
        self.assertIsNone(by_rule(view, blade(peach, shield)))                                               # the 桃 is worth 20 kept, and is 26 with the other card
        self.assertEqual(answer(hero(view, "AI1", "xiahoudun"), blade(peach, shield)), ("stop", "pass_optional_choice"))
        self.assertEqual(answer(set_players(view, P1={"hp": 2}), blade(peach, shield)), (f"continue:{peach}", "a_card_lent_its_kind"))   # down to two vigour it is lent
        self.assertEqual(answer(set_players(view, AI1={"hp": 1}), blade(peach, shield)), (spear.choice_id, "two_cards_as_the_kill"))     # the seat's last vigour: 56 against 26
        self.assertEqual(answer(engine.observation_for("P1"), blade(peach, shield)), (spear.choice_id, "two_cards_as_the_kill"))         # the seat is not told
        engine, (one, two) = seated("guanyu", [("tao", "hearts"), ("tao", "hearts")])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), blade(one, two)), (spear.choice_id, "two_cards_as_the_kill"))   # two 桃 are 20: less than the damage
        self.assertEqual(answer(hero(struck(engine.observation_for("P1"), "AI1"), "AI1", "xiahoudun"), blade(one, two)), ("stop", "pass_optional_choice"))   # and more than 14
        engine, (one, two) = seated("zhaoyun", [("shan", None), ("shan", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), blade(one, two)), (f"continue:{min(one, two)}", "a_card_lent_its_kind"))   # 龙胆: a second 闪 is spare
        engine, (peach, bridge) = seated("caocao", [("tao", None), ("dismantle", None)])
        whole = set_players(struck(engine.observation_for("P1"), "AI1"), AI1={"skills": ()})
        self.assertEqual(answer(whole, blade(peach, bridge)), ("stop", "pass_optional_choice"))                      # 26 against 26 is not worth more
        engine, (peach, bridge, flash) = seated("caocao", [("tao", None), ("dismantle", None), ("shan", None)])
        whole = set_players(struck(engine.observation_for("P1"), "AI1"), AI1={"skills": ()})
        self.assertEqual(answer(whole, blade(peach, bridge, flash)), (spear.choice_id, "two_cards_as_the_kill"))      # the two worth the least kept: 25, not the 39 of the dearest
        engine, (flash, peach) = seated("caocao", [("shan", None), ("tao", None)])
        self.assertIsNone(by_rule(struck(engine.observation_for("P1"), "AI1"), blade(flash, peach)))         # nothing lends, and 39 is more than the damage
        self.assertEqual(answer(set_players(struck(engine.observation_for("P1"), "AI1"), AI1={"hp": 1}), blade(flash, peach)),
                         (spear.choice_id, "two_cards_as_the_kill"))

    def test_the_bow_takes_the_mount_worth_most_and_the_feedback_the_piece_worth_most_or_a_card_of_the_hand(self):
        engine, (negate,) = seated("caocao", [("negate", None)])
        view = engine.observation_for("P1")
        minus, plus = card_of("zixing"), card_of("jueying")
        self.assertEqual(answer(view, asked("kirin_bow", option("pass", "pass"), option(f"mount:{minus}", "mount", minus), option(f"mount:{plus}", "mount", plus))),
                         (f"mount:{plus}", "the_mount_worth_most_to_the_seat_wearing_it"))
        armour, horse = card_of("bagua_formation"), card_of("chitu")
        self.assertEqual(answer(view, asked("fankui", option("pass", "pass"), option("take_random_hand", "take_hidden"),
                                            option(f"take:{armour}", "take_public", armour), option(f"take:{horse}", "take_public", horse))),
                         (f"take:{armour}", "the_equipment_worth_most_to_the_seat_wearing_it"))
        self.assertEqual(answer(view, asked("fankui", option("pass", "pass"), option("take_random_hand", "take_hidden"), option(f"take:{horse}", "take_public", horse))),
                         (f"take:{horse}", "the_equipment_worth_most_to_the_seat_wearing_it"))
        self.assertEqual(answer(view, asked("fankui", option("pass", "pass"), option("take_random_hand", "take_hidden"))),
                         ("take_random_hand", "a_card_of_the_hand"))

    def test_the_naked_robe_is_taken_only_with_something_in_the_hand_that_it_makes_stronger(self):
        engine, (flash, negate, kill) = seated("xuchu", [("shan", None), ("negate", None), ("sha", None)])
        request = asked("luoyi", option("yes", "yes"), option("pass", "pass"))
        empty = set_players(engine.observation_for("P1"), P1={"own_hand_card_ids": ()})
        self.assertEqual(answer(empty, request), ("pass", "nothing_in_the_hand_to_make_stronger"))
        kept = set_players(engine.observation_for("P1"), P1={"own_hand_card_ids": (flash, negate)})
        self.assertEqual(answer(kept, request), ("pass", "nothing_in_the_hand_to_make_stronger"))
        self.assertEqual(answer(engine.observation_for("P1"), request), ("yes", "a_kill_or_a_duel_in_the_hand_to_make_stronger"))
        put_equipment(engine, "P1", "serpent_spear")
        self.assertEqual(answer(set_players(engine.observation_for("P1"), P1={"own_hand_card_ids": (flash, negate)}), request),
                         ("yes", "a_kill_or_a_duel_in_the_hand_to_make_stronger"))                            # two cards make a 杀
        engine, (kill,) = seated("xuchu", [("sha", None)])
        put_equipment(engine, "P1", "serpent_spear")
        self.assertEqual(answer(set_players(engine.observation_for("P1"), P1={"own_hand_card_ids": (card_of("tao"),)}), request),
                         ("pass", "nothing_in_the_hand_to_make_stronger"))                                     # one card makes no 杀
        for hero_id, cards, expected in (("guanyu", [("duel", None)], "yes"), ("guanyu", [("tao", "hearts")], "yes"),       # 武圣: any red card
                                         ("guanyu", [("dismantle", "spades")], "pass"), ("zhaoyun", [("shan", None)], "yes")):   # 龙胆: a 闪
            engine, (card,) = seated(hero_id, cards)
            self.assertEqual(answer(engine.observation_for("P1"), request),
                             (expected, "a_kill_or_a_duel_in_the_hand_to_make_stronger" if expected == "yes" else "nothing_in_the_hand_to_make_stronger"))


class FireAttackTests(unittest.TestCase):
    """The 火攻 (2026-12-25, the flow of the discard): what the target shows cannot be told -- the hand of the user
    is not seen, and no suit is safer than another --, so the first card of the hand is shown; a card of the suit it
    showed is thrown away where the wound is worth more than that card is to keep, and never at a seat on the
    computer's side."""

    def test_the_first_card_of_the_hand_is_shown(self):
        engine, _cards = seated("caocao", [("tao", None)])
        request = asked("fire_attack_show", option("show:first", "show"), option("show:second", "show"))
        self.assertEqual(answer(engine.observation_for("P1"), request), ("show:first", "the_first_card_of_the_hand"))

    def payment(self, *cards: str) -> DecisionRequest:
        return asked("fire_attack_discard", option("pass", "pass"),
                     *(option(f"discard:{card}", "discard", card) for card in cards), target_id="AI1")

    def test_the_card_is_thrown_where_the_wound_is_worth_more_than_it(self):
        engine, (one, other) = seated("caocao", [("sha", None), ("sha", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), self.payment(one, other)),
                         (f"discard:{min(one, other)}", "the_damage_is_worth_more_than_the_card_kept"))    # two 杀: 6 against 26
        engine, (peach, flash) = seated("caocao", [("tao", None), ("shan", None)])
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), self.payment(peach, flash)),
                         (f"discard:{flash}", "the_damage_is_worth_more_than_the_card_kept"))               # the 闪 before the last 桃

    def test_it_is_not_paid_at_a_seat_on_the_computer_s_side(self):
        engine, (one, other) = seated("zhangfei", [("sha", None), ("sha", None)],
                                      mode="five_player_identity", roles=FIVE)
        self.assertEqual(answer(struck(engine.observation_for("P1"), "AI1"), self.payment(one, other)),
                         ("pass", "the_seat_is_on_the_computer_s_side"))


class UsedAsTests(unittest.TestCase):
    """What a skill lent a card as is told to the computer where the card lies (PENDING 91, the computer's half)."""

    def lent(self, hero="daqiao", roles=("loyalist", "lord", "rebel", "rebel", "turncoat")):
        engine = five(hero, roles, public=True)
        diamond = put_hand(engine, "P1", "sha", suit="diamonds")
        submit(engine, ActionIntent("P1", skill_id="guose", cost_card_ids=(diamond,), target_ids=("AI1",)))
        return engine, diamond

    def test_the_view_tells_what_a_card_in_a_judgement_zone_was_used_as_and_the_computer_takes_it_for_that(self):
        engine, diamond = self.lent()
        for viewer in ("P1", "AI1", "AI2"):
            seat_seen = next(player for player in engine.observation_for(viewer).players if player.player_id == "AI1")
            self.assertEqual((seat_seen.judgment_card_ids, seat_seen.judgment_used_as), ((diamond,), ("indulgence",)))
            self.assertEqual(judgment_kinds(seat_seen), {"indulgence"})
        plain_view = make_observation(engine.state, "P1")
        plain = next(player for player in plain_view.players if player.player_id == "AI1")
        self.assertEqual((plain.judgment_used_as, judgment_kinds(plain)), ((None,), {"sha"}))       # a view made without the engine's record
        seen = next(player for player in engine.observation_for("P1").players if player.player_id == "AI1")
        self.assertEqual(judgment_kinds(replace(seen, judgment_card_ids=(card_of("indulgence"),), judgment_used_as=())), {"indulgence"})
        dismantle = put_hand(engine, "P1", "dismantle")
        view = engine.observation_for("P1")
        self.assertEqual(card_score(view, play("dismantle", dismantle, "AI1"), believes(view)), 40)
        self.assertEqual(card_score(plain_view, play("dismantle", dismantle, "AI1")), -10)         # by its face: nothing to take off an ally

class ThePeasantAidTests(unittest.TestCase):
    """斗地主: the peasant who is left after its partner died picks between one vigour and two cards -- whole
    vigour is drawn for, a wound is healed (2026-12-16, the mode's rules)."""

    def test_whole_vigour_is_drawn_for_and_a_wound_is_healed(self) -> None:
        engine = make_engine()
        view = engine.observation_for("P1")
        request = asked("peasant_aid", option("heal", "回复1点体力"), option("draw", "摸两张牌"))
        whole = replace(view, players=tuple(
            replace(player, hp=player.max_hp) if player.player_id == "P1" else player
            for player in view.players))
        self.assertEqual(by_rule(whole, request, None), ("draw", "the_vigour_is_whole"))
        wounded = replace(view, players=tuple(
            replace(player, hp=1) if player.player_id == "P1" else player
            for player in view.players))
        self.assertEqual(by_rule(wounded, request, None), ("heal", "the_vigour_is_worth_more_than_the_cards"))
