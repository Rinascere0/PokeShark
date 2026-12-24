"""What a skill of the wild kingdom is worth to the computer and how its questions are answered
(``engine/ai_wild.py``), since stage 6 of the plan (#33): the buttons that said nothing of themselves now say
what they do by what the view shows, the questions whose hint picked wrongly are answered by what either way is
worth, and a blow that names a seat on the computer's own side is not laid whatever the skill says.

The values here are what a probe printed in these scenes (the probe is kept in the round's folder, not in the
suite).  What is pinned is that each rule moves the value the way it says and by how much -- never that the
numbers are the best there are: whether the computer plays better is the arena's to say."""
from __future__ import annotations

import unittest

from pokeshark.data.modes import Difficulty, Identity
from pokeshark.engine.actions import ActionIntent, GameAction
from pokeshark.engine.ai import _by_hint
from pokeshark.engine.ai_beliefs import infer_public_identities
from pokeshark.engine.ai_cards import DECLINED
from pokeshark.engine.ai_wild import answer, score
from tests.test_ai_skills import asked, option, seat
from tests.test_stage2_rules import PassAI, make_engine, put_equipment, put_hand
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.state import Visibility

REBEL_TABLE = ("lord", "rebel", "rebel", "rebel", "loyalist")
"""Zipped over the seats as create_match lays them out -- AI1, AI2, AI4, AI3, P1 --: AI1 the lord, AI2, AI4
and AI3 rebels, P1 a loyalist -- the sides are public, so every rule sees them."""
WHOLE_TABLE = ("lord", "rebel", "rebel", "rebel", "rebel")
"""Everyone but the lord a rebel: what the reach rules of 大喊 and 地震 need to go off."""


def five(hero: str = "caocao", roles: tuple[str, ...] = REBEL_TABLE) -> object:
    """The five-player game, the identities public, the hand of P1 empty."""
    engine = make_engine("five_player_identity", hero, identity=Identity.LORD)
    for player, role in zip(engine.state.players, roles):
        player.identity = role
        player.identity_public = True
    for card_id in tuple(engine._zone("P1.hand").card_ids):
        engine._move(card_id, "draw_pile", owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
    return engine


def five_wild(hero: str, roles: tuple[str, ...] = REBEL_TABLE) -> object:
    """``five`` with a hero of the wild kingdom (``make_engine`` reads the standard pool alone): the identities are
    public, the dealt hand goes back under the pile -- the scenes lay their own."""
    from pokeshark.engine.gameplay import GameEngine
    from pokeshark.engine.match import create_match, resolve_roster
    from pokeshark.engine.state import GamePhase
    roster = resolve_roster(mode_id="five_player_identity", player_hero_id=hero, seed=20260925, hero_pool="all")
    state = create_match(roster, human_player_ids=frozenset({"P1"}))
    for player, role in zip(state.players, roles):
        player.identity = role
        player.identity_public = True
    state.players.sort(key=lambda player: (player.player_id != "P1", player.player_id))
    for index, player in enumerate(state.players):
        player.seat_index = index
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = 3
    engine = GameEngine(state, ai=PassAI())
    for card_id in tuple(engine._zone("P1.hand").card_ids):
        engine._move(card_id, "draw_pile", owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
    return engine


def whole(engine) -> object:
    """Every seat at four vigour: the probes and the scenes say whose vigour is whose."""
    for player in engine.state.players:
        player.hp = 4
    return engine


def button(skill_id: str, *targets: str, card_id: str | None = None, choice: str | None = None) -> GameAction:
    """A button of the wild kingdom as the engine offers it (``skill:<id>[:<target>]``), or a card a skill turns
    into another kind (``play:<kind>[:<card>][:<target>]`` with the skill and the kind on the intent)."""
    head = "kill" if choice == "sha" else (choice or skill_id)
    action_id = ":".join(["skill" if choice is None else "play", head,
                          *([card_id.removeprefix("card:")] if card_id else []), *targets])
    return GameAction(action_id, skill_id, ActionIntent("P1", card_id=card_id, skill_id=skill_id,
                                                       choice=choice, target_ids=targets))


def pile(engine, player_id: str, pile_id: str, *kinds: str, over: str | None = None) -> None:
    """Cards laid over a seat as the pile named: one of each kind, drawn from the hand of P1."""
    for kind in kinds:
        card = put_hand(engine, "P1", kind)
        list(engine.put(SKILLS["xuqi"] if pile_id == "qi" else SKILLS["miwu"], "P1", pile_id, (card,), over=over))


class WildCase(unittest.TestCase):
    """The scenes every class here builds on."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.table = whole(five())
        cls.view = cls.table.observation_for("P1")


class ButtonsOfTheirOwnTests(WildCase):
    """The buttons whose worth is what they do by what the view shows."""

    def test_a_blow_over_the_table_weighs_the_friends_in_reach_and_the_revenge_it_invites(self):
        armed = whole(five(roles=REBEL_TABLE))
        put_equipment(armed, "P1", "qinggang_sword")           # a reach of two: AI1 near, AI2 and AI3 far
        view = armed.observation_for("P1")
        self.assertEqual(score(view, button("dahan", "AI1"), None, ()), 22)      # three foes, one friend in reach
        self.assertEqual(score(view, button("dizhen", "AI1"), None, ()), DECLINED)   # the limited use wants more
        over = whole(five(roles=WHOLE_TABLE))
        put_equipment(over, "P1", "qinggang_sword")
        view = over.observation_for("P1")
        self.assertEqual(score(view, button("dahan", "AI1"), None, ()), 44)
        self.assertEqual(score(view, button("dizhen", "AI1"), None, ()), 34)
        over._player("AI1").hp = 3
        view = over.observation_for("P1")
        self.assertEqual(score(view, button("dahan", "AI1"), None, ()), 32)      # the survivor may deem a 杀 back
        self.assertEqual(score(view, button("dizhen", "AI1"), None, ()), 24)     # the weaker cost the hero a vigour
        bare = whole(five(roles=WHOLE_TABLE))
        view = bare.observation_for("P1")                       # a reach of one: the two neighbours only
        self.assertEqual(score(view, button("dahan", "AI1"), None, ()), 22)
        self.assertEqual(score(view, button("dizhen", "AI1"), None, ()), DECLINED)

    def test_an_arm_is_laid_only_where_a_blow_will_swing_it(self):
        view = self.view
        self.assertEqual((score(view, button("dianran"), None, ()), score(view, button("huawu"), None, ())),
                         (DECLINED, DECLINED))
        armed = self.table
        put_hand(armed, "P1", "sha")
        view = armed.observation_for("P1")
        self.assertEqual((score(view, button("dianran"), None, ()), score(view, button("huawu"), None, ())),
                         (25, 40))
        # 静电 is a button of the play phase again (2026-12-17, the second wording): worth 15 where a 杀 is
        # held to make thunder of, nothing where none is
        self.assertEqual(score(view, button("jingdian"), None, ()), 15)
        bare = whole(five(roles=REBEL_TABLE))
        self.assertEqual(score(bare.observation_for("P1"), button("jingdian"), None, ()), DECLINED)

    def test_the_arms_take_a_kill_of_any_kind(self):
        """PENDING 125 (2026-12-24): the five arms asked for the plain 杀 alone, and a hand of nothing but a 火杀
        or a 雷杀 laid none of them.  The values are what a probe printed (the round's folder) -- the same numbers
        the plain kind's hand scores, for either of the two new ones, alone in the hand."""
        for kind in ("sha_fire", "sha_thunder"):
            with self.subTest(kind=kind):
                engine = whole(five_wild("infernape"))
                for _ in range(3):
                    pile(engine, "P1", "qi", "tao")
                put_hand(engine, "P1", kind)
                engine.set_state("P1", "gongshi")
                engine.set_state("P1", "shoushi")
                engine.set_state("P1", "gongshi", on=False)     # the stance scenes above
                view = engine.observation_for("P1")
                self.assertEqual((score(view, button("dianran"), None, ()), score(view, button("huawu"), None, ()),
                                  score(view, button("jingdian"), None, ()), score(view, button("qipo"), None, ()),
                                  score(view, button("zhuanshi"), None, ())), (25, 40, 15, 18, 8))

    def test_the_strike_that_is_returned_is_worth_the_blow_only_where_it_ends_the_target(self):
        view = self.view
        self.assertEqual(score(view, button("yingxi", "AI1"), None, ()), DECLINED)
        self.assertEqual(score(seat(view, AI1={"hp": 2}), button("yingxi", "AI1"), None, ()), 6)
        self.assertEqual(score(seat(view, AI1={"hp": 1}), button("yingxi", "AI1"), None, ()), 12)
        friends = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        self.assertEqual(score(friends.observation_for("P1"), button("yingxi", "AI1"), None, ()), DECLINED)

    def test_a_charge_is_worth_what_the_deemed_blow_is_at_the_seat(self):
        view = self.view
        self.assertEqual(score(view, button("zhadan", "AI1"), None, ()), 66)
        friends = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        self.assertEqual(score(friends.observation_for("P1"), button("zhadan", "AI1"), None, ()), DECLINED)

    def test_the_limited_and_the_free_buttons(self):
        view = self.view
        self.assertEqual(score(view, button("nilin", "AI1"), None, ()), 13)
        friends = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        self.assertEqual(score(friends.observation_for("P1"), button("nilin", "AI1"), None, ()), DECLINED)
        self.assertEqual((score(view, button("huiguang"), None, ()), score(view, button("shengxing"), None, ())),
                         (11, 10))
        # the lord's ceiling is one over the vigour the table starts at: nobody wounded is everybody at its ceiling
        upright = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        upright._player("P1").hp = upright._player("P1").max_hp
        self.assertEqual(score(upright.observation_for("P1"), button("yueguang"), None, ()), 4)
        wounded = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        wounded._player("AI1").hp = 2
        self.assertEqual(score(wounded.observation_for("P1"), button("yueguang"), None, ()), 9)

    def test_qipo_is_laid_only_while_the_pile_keeps_it_and_a_blow_stands_behind_it(self):
        engine = whole(five())
        pile(engine, "P1", "qi", "tao")
        put_hand(engine, "P1", "sha")
        self.assertEqual(score(engine.observation_for("P1"), button("qipo"), None, ()), DECLINED)
        pile(engine, "P1", "qi", "tao")
        put_hand(engine, "P1", "sha")
        self.assertEqual(score(engine.observation_for("P1"), button("qipo"), None, ()), DECLINED)
        pile(engine, "P1", "qi", "tao")
        put_hand(engine, "P1", "sha")
        self.assertEqual(score(engine.observation_for("P1"), button("qipo"), None, ()), 18)

    def test_purification_is_spent_on_the_fog_worth_clearing(self):
        engine = whole(five())
        pile(engine, "AI1", "fog", "shan", "shan", "shan", over="AI1")
        self.assertEqual(score(engine.observation_for("P1"), button("jinghua"), None, ()), 33)
        engine = whole(five())
        pile(engine, "AI1", "fog", "shan", over="AI1")
        self.assertEqual(score(engine.observation_for("P1"), button("jinghua"), None, ()), DECLINED)
        engine = whole(five())
        pile(engine, "AI4", "fog", "shan", "shan", "shan", over="AI4")
        self.assertEqual(score(engine.observation_for("P1"), button("jinghua"), None, ()), DECLINED)

    def test_the_stance_is_switched_to_the_attack_where_a_blow_stands_behind_it(self):
        engine = whole(five())
        put_hand(engine, "P1", "sha")
        engine.set_state("P1", "gongshi")
        self.assertEqual(score(engine.observation_for("P1"), button("zhuanshi"), None, ()), DECLINED)
        engine.set_state("P1", "shoushi")
        engine.set_state("P1", "gongshi", on=False)
        view = engine.observation_for("P1")
        self.assertEqual(score(view, button("zhuanshi"), None, ()), 8)
        self.assertIn("shoushi", view.players[0].states)
        engine = whole(five())
        engine.set_state("P1", "shoushi")
        self.assertEqual(score(engine.observation_for("P1"), button("zhuanshi"), None, ()), DECLINED)


    def test_the_button_that_only_unmasks_is_never_worth_it(self):
        self.assertEqual(score(self.view, button("huanying"), None, ()), DECLINED)


class DeemedTests(WildCase):
    """舞步 and 技师: a card of the hand as another kind is worth what the kind is worth, less what the card
    was worth kept; the 杀 of 技师 cannot be answered with a 闪."""

    def test_a_card_turned_into_another_kind_is_worth_the_kind_less_what_it_was_kept_for(self):
        engine = whole(five())
        trick = put_hand(engine, "P1", "draw_two")
        view = engine.observation_for("P1")
        self.assertEqual(score(view, button("wubu", "AI1", card_id=trick, choice="sha"), None, ()), 64)
        self.assertEqual(score(view, button("jishi", "AI1", card_id=trick, choice="sha"), None, ()), 72)
        kill = put_hand(engine, "P1", "sha")
        view = engine.observation_for("P1")
        self.assertEqual(score(view, button("wubu", "AI1", card_id=kill, choice="duel"), None, ()), 7)


class AnswerTests(WildCase):
    """The questions of the wild kingdom whose hint picked wrongly or fell through."""

    def test_what_shengquan_pays_is_what_is_worth_the_least_kept(self):
        engine = whole(five())
        tao = put_hand(engine, "P1", "tao")
        kill = put_hand(engine, "P1", "sha")
        view = engine.observation_for("P1")
        request = asked("shengquan:card", option(f"use:{tao}", "use", tao), option(f"use:{kill}", "use", kill))
        self.assertEqual(answer(view, request), (f"use:{kill}", "the_cards_worth_least_kept"))
        request = asked("shengquan:card", option(f"use:{kill}", "use", kill), option(f"use:{tao}", "use", tao))
        self.assertEqual(answer(view, request), (f"use:{kill}", "the_cards_worth_least_kept"))

    def test_the_extra_targets_of_a_juggled_strike_are_the_seats_against_it_weakest_first(self):
        engine = whole(five(roles=("lord", "rebel", "rebel", "rebel", "loyalist")))
        view = seat(engine.observation_for("P1"), AI1={"hp": 1}, AI2={"hp": 4}, AI3={"hp": 3}, AI4={"hp": 2})
        request = asked("zashua:extra", option("pass", "pass"), option("target:AI1", "target", "AI1"),
                        option("target:AI2", "target", "AI2"), option("target:AI3", "target", "AI3"),
                        option("target:AI4", "target", "AI4"), least=0, most=2)
        self.assertEqual(answer(view, request), (("target:AI1", "target:AI3"), "the_seats_against_it"))
        request = asked("zashua:extra", option("pass", "pass"), option("target:AI1", "target", "AI1"),
                        option("target:AI4", "target", "AI4"), least=0, most=1)
        self.assertEqual(answer(view, request), ("target:AI1", "the_seats_against_it"))
        request = asked("zashua:extra", option("pass", "pass"), option("target:AI4", "target", "AI4"),
                        least=0, most=2)
        self.assertEqual(answer(view, request), ("pass", "no_seat_against_it_worth_naming"))
        request = asked("zashua:extra", option("target:AI4", "target", "AI4"), least=0, most=2)
        self.assertEqual(answer(view, request), ((), "no_seat_against_it_worth_naming"))

    def test_a_trick_of_mischief_names_a_seat_against_the_computer(self):
        engine = whole(five(roles=REBEL_TABLE))
        view = seat(engine.observation_for("P1"), AI1={"hp": 2}, AI2={"hp": 4}, AI4={"hp": 1})
        request = asked("ezuo:target", option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"),
                        option("target:AI4", "target", "AI4"))
        self.assertEqual(answer(view, request), ("target:AI1", "the_seats_against_it"))

    def test_scales_are_stripped_while_two_more_of_them_stand(self):
        engine = whole(five(roles=REBEL_TABLE))
        for player_id in ("AI2", "AI3", "AI4"):
            engine.set_state(player_id, "lin")
        view = engine.observation_for("P1")
        request = asked("nilin:what", option("hurt", "hurt"), option("more", "more"), option("both", "both"))
        self.assertEqual(answer(view, request), ("more", "strips_the_scales_of_the_others"))
        for player_id in ("AI3", "AI4"):
            engine.set_state(player_id, "lin", on=False)
        engine.set_state("AI2", "lin")
        self.assertEqual(answer(engine.observation_for("P1"), request),
                         ("hurt", "the_blow_where_no_other_scales_stand"))

    def test_purification_names_the_enemy_whose_fog_is_worth_clearing(self):
        engine = whole(five(roles=REBEL_TABLE))
        view = engine.observation_for("P1")
        request = asked("jinghua:who", option("stop", "stop"), option("AI1", "target"), option("AI4", "target"))
        self.assertEqual(answer(view, request), ("stop", "no_fog_worth_the_limited_use"))
        pile(engine, "AI4", "fog", "shan", "shan", over="AI4")
        self.assertEqual(answer(engine.observation_for("P1"), request), ("stop", "no_fog_worth_the_limited_use"))
        pile(engine, "AI1", "fog", "shan", over="AI1")     # one fog: not worth the limited use either
        self.assertEqual(answer(engine.observation_for("P1"), request), ("stop", "no_fog_worth_the_limited_use"))
        pile(engine, "AI1", "fog", "shan", "shan", over="AI1")
        self.assertEqual(answer(engine.observation_for("P1"), request), ("AI1", "the_fog_worth_clearing"))

    def test_a_trick_of_legerdemain_swaps_where_nothing_of_its_own_is_worn(self):
        engine = whole(five())
        view = engine.observation_for("P1")
        request = asked("xifa:choose", option("swap", "swap"), option("trade", "trade"))
        self.assertEqual(answer(view, request), ("swap", "swaps_where_it_wears_nothing"))
        put_equipment(engine, "P1", "qinggang_sword")
        self.assertEqual(answer(engine.observation_for("P1"), request), ("trade", "trades_a_card_of_the_hand"))

    def test_the_chooser_of_faguang_goes_by_whose_side_the_hero_stands_on(self):
        """发光 asks each seat the hero named, and the hint took its first: a friend holding a 杀 struck the
        hero, an enemy without one let it draw.  The chooser is asked in the hero's turn, so the hero is the
        current player (P1) -- 2026-12-24, the AI line's owed follow-up."""
        # five_wild zips the roles over the seats as create_match laid them out (AI1, AI2, AI4, AI3, P1):
        # AI1, AI2 and AI3 rebels, AI4 a loyalist, P1 the lord -- all public
        engine = whole(five_wild("starmie", roles=("rebel", "rebel", "loyalist", "rebel", "lord")))
        for seat in ("AI1", "AI4"):
            for card_id in tuple(engine._zone(f"{seat}.hand").card_ids):
                engine._move(card_id, "draw_pile", owner_id=None, controller_id=None,
                             visibility=Visibility.HIDDEN)
        every = asked("ask:faguang:choose", option("sha", "sha"), option("draw", "draw"),
                      option("take", "take"))
        no_kill = asked("ask:faguang:choose", option("draw", "draw"), option("take", "take"))
        # an enemy strikes where a 杀 can be had
        put_hand(engine, "AI1", "sha")
        self.assertEqual(answer(engine.observation_for("AI1"), every), ("sha", "strikes_the_enemy_hero"))
        # without one it takes a card of the shown hand
        self.assertEqual(answer(engine.observation_for("AI1"), no_kill), ("take", "takes_a_card_of_the_enemy"))
        # where the deemed 杀 back could end it -- a vigour left, no 闪 to answer with -- it lets the hero draw
        engine._player("AI1").hp = 1
        self.assertEqual(answer(engine.observation_for("AI1"), no_kill), ("draw", "lets_the_hero_draw"))
        put_hand(engine, "AI1", "shan")
        self.assertEqual(answer(engine.observation_for("AI1"), no_kill), ("take", "takes_a_card_of_the_enemy"))
        # a friend lets the hero draw, a 杀 of its own or not
        put_hand(engine, "AI4", "sha")
        self.assertEqual(answer(engine.observation_for("AI4"), every), ("draw", "lets_the_hero_draw"))

    def test_the_vigour_stars_pay_the_ceiling(self):
        engine = whole(five())
        request = asked("shengxing:pay", option("vigour", "pay"), option("max", "pay"))
        self.assertEqual(answer(engine.observation_for("P1"), request), ("max", "pays_the_ceiling_of_vigour"))

    def test_an_enemy_is_named_by_its_vigour_and_then_by_its_hand(self):
        engine = whole(five(roles=REBEL_TABLE))
        view = seat(engine.observation_for("P1"), AI1={"hp": 4, "hand_count": 3}, AI2={"hp": 4, "hand_count": 1})
        request = asked("t:seats", option("target:AI1", "target", "AI1"), option("target:AI2", "target", "AI2"))
        self.assertEqual(_by_hint(view, request, {"pick": "enemy"}), "target:AI2")
        view = seat(engine.observation_for("P1"), AI1={"hp": 2, "hand_count": 3}, AI2={"hp": 4, "hand_count": 0})
        self.assertEqual(_by_hint(view, request, {"pick": "enemy"}), "target:AI1")


class ThePipelineTests(WildCase):
    """Where the wild worth stands in the pipeline, and what still falls to what the skill says of itself."""

    def test_a_blow_at_a_seat_on_the_computers_own_side_is_not_laid_whatever_the_skill_says(self):
        friends = whole(five(roles=("lord", "loyalist", "rebel", "rebel", "turncoat")))
        view = friends.observation_for("P1")
        for skill_id in ("yingxi", "yingyong", "zhadan", "yanggong", "zashua", "reyan", "shengquan", "ezuo"):
            with self.subTest(skill=skill_id):
                self.assertEqual(score(view, button(skill_id, "AI1"), None, ()), DECLINED)

    def test_what_no_rule_here_names_still_says_what_the_skill_says(self):
        from pokeshark.engine.ai import _scored
        told = GameAction("skill:yuzhi", "预知", ActionIntent("P1", skill_id="yuzhi"))
        self.assertEqual(_scored(self.view, told, None, (told,)), ("baseline", 40))
        wild = button("yingxi", "AI1")
        self.assertEqual(_scored(self.view, wild, infer_public_identities(self.view), (wild,)), ("wild", DECLINED))
