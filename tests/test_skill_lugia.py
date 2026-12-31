"""The skills of 洛奇亚 (lugia): 深鳞, 气旋, and the legendary 海神."""

from __future__ import annotations

from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.engine.state import ControlType

from tests.skill_case import PASS, YES, Router, SkillCase, finish_turn, option

DUEL = ("lugia", "caocao")


class ShenlinTests(SkillCase):
    def test_unwounded_the_first_blow_of_the_round_is_one_less(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        self.told(engine, mark, "受到曹操造成的1点技能伤害")
        self.assertEqual(self.hp(engine, "P1"), 3)

    def test_the_gate_says_whose_query_cut_landed(self) -> None:
        # PENDING 142: the damage gate names the skill whose query-side cut landed (2027-01-01)
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        self.assertEqual(self.lines(engine, mark),
                         ["洛奇亚发动深鳞，本次伤害-1。", "洛奇亚受到曹操造成的1点技能伤害，体力降至3。"])

    def test_a_cut_to_nothing_is_said_before_the_prevented_line(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, None, kind=DamageKind.SKILL)
        self.assertEqual(self.lines(engine, mark),
                         ["洛奇亚发动深鳞，本次伤害-1。", "对洛奇亚的伤害被防止。"])
        self.assertEqual(self.hp(engine, "P1"), 4)

    def test_once_a_round_the_second_blow_lands_whole(self) -> None:
        engine = self.scene(DUEL)
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        self.assertEqual(self.hp(engine, "P1"), 1)


class QixuanTests(SkillCase):
    def test_a_black_card_is_an_uncounted_sha_at_two(self) -> None:
        # two seats are named with the click (the button names them all; no ask for seats more)
        from dataclasses import replace

        from tests.test_stage2_rules import submit

        engine = self.scene(("lugia", "caocao", "caocao"))
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        intent = next(item.intent for item in engine.available_actions("P1")
                      if item.action_id.startswith("skill:qixuan"))
        submit(engine, replace(intent, target_ids=("AI1", "AI2"), named_targets=True), Router({
            "qixuan:card": lambda r: option(r, value=black),
            "shan": PASS,
        }))
        self.told(engine, mark, "视为对2名角色使用【杀】")

    def test_where_shenlin_fired_the_round_it_draws_after(self) -> None:
        engine = self.scene(DUEL)
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        # the first blow of the round: 深鳞 lowers it and is spent
        self.harm(engine, "AI1", "P1", 2, None, kind=DamageKind.SKILL)
        mark = len(self.texts(engine))
        self.acted(engine, "skill:qixuan", Router({
            "qixuan:card": lambda r: option(r, value=black),
            "qixuan:seat": lambda r: ("target:AI1",),
            "shan": PASS,
        }))
        self.told(engine, mark, "摸1张牌")

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-26, the user's
        report of a game where it fired twice in one turn)."""
        from dataclasses import replace

        from tests.test_stage2_rules import submit

        engine = self.scene(DUEL)
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        intent = next(item.intent for item in engine.available_actions("P1")
                      if item.action_id.startswith("skill:qixuan"))
        submit(engine, replace(intent, target_ids=("AI1",), named_targets=True), Router({
            "qixuan:card": lambda r: option(r, value=black),
            "shan": PASS,
        }))
        self.assertFalse([item for item in engine.available_actions("P1")
                          if item.action_id.startswith("skill:qixuan")])


class TheRoundOfALandlordGameTests(SkillCase):
    """斗地主: the landlord opens the game where it is seated, not at the head of the row, and the turn after its
    own is of the same round.  The round counted from the head of the row: the landlord's opening turn ran in a
    round before the first, and the first round began at the head seat's first turn -- what 深鳞 spent in the
    opening, 洛奇亚's 气旋 of the very next turn could not see (2026-12-26, the user's report).  Since that day
    the cycle's seat is the one the game's first turn began at."""

    def laid(self):
        roster = resolve_roster(mode_id="two_heroes", player_hero_id="lugia", seed=20261226,
                                hero_ids=("lugia", "caocao", "mewtwo"),
                                identities={"P1": "peasant", "AI1": "peasant", "AI2": "landlord"})
        state = create_match(roster, human_player_ids=frozenset({"P1"}))
        self.assertEqual([(p.player_id, p.seat_index, p.identity) for p in state.players],
                         [("P1", 0, "peasant"), ("AI1", 1, "peasant"), ("AI2", 2, "landlord")])
        for player in state.players:
            player.control = ControlType.HUMAN          # every seat is the test's to play
        engine = GameEngine(state)
        engine.segments = True
        return engine

    def advance(self, engine, route, stop, most: int = 40) -> None:
        for _ in range(most):
            if engine.finished:
                return
            if engine.pending_request is not None:
                request = engine.pending_request
                if stop(request):
                    return
                engine.answer_prompt(route(request))
                continue
            if stop(engine.state.current_player_id):
                return
            finish_turn(engine, route)

    def test_the_cyclone_of_the_next_turn_sees_the_deep_scales_of_the_opening(self) -> None:
        engine = self.laid()
        route = Router()
        engine.start()
        self.assertEqual(engine.state.round_number, 1)   # the opening turn opens the first round
        unwounded = self.hp(engine, "P1")
        self.harm(engine, "AI2", "P1", 1, None, kind=DamageKind.SKILL)   # 深鳞 lowers it and is spent
        self.assertEqual((self.hp(engine, "P1"), engine.state.round_number, engine.times_used("P1", "shenlin", "round")),
                         (unwounded, 1, 1))
        self.advance(engine, route, lambda at: getattr(at, "player_id", at) == "P1" and engine.state.turn_number >= 2)
        self.assertEqual((engine.state.turn_number, engine.state.round_number), (2, 1))
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        from dataclasses import replace

        from tests.test_stage2_rules import submit

        intent = next(item.intent for item in engine.available_actions("P1")
                      if item.action_id.startswith("skill:qixuan"))
        submit(engine, replace(intent, target_ids=("AI2",), named_targets=True), Router({
            "qixuan:card": lambda r: option(r, value=black),
            "shan": PASS,
        }))
        self.told(engine, mark, "摸1张牌")


class HaishenTests(SkillCase):
    def test_the_legendary_lowers_another_johto_seat_s_blow_by_a_card(self) -> None:
        engine = self.scene(("lugia", "hooh", "caocao", "caocao", "caocao"))
        engine.designate_leader("P1")
        paid = self.give(engine, "P1", "tao")[0]
        mark = len(self.texts(engine))
        route = Router({
            "haishen": YES,
            "haishen:pay": lambda r: option(r, value=paid),
        })
        self.harm(engine, "AI2", "AI1", 2, route, kind=DamageKind.SKILL)
        self.told(engine, mark, "受到的伤害-1")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_brought_to_nothing_the_seat_draws(self) -> None:
        engine = self.scene(("lugia", "hooh", "caocao", "caocao", "caocao"))
        engine.designate_leader("P1")
        paid = self.give(engine, "P1", "tao")[0]
        before = len(self.cards(engine, "AI1"))
        route = Router({
            "haishen": YES,
            "haishen:pay": lambda r: option(r, value=paid),
        })
        self.harm(engine, "AI2", "AI1", 1, route, kind=DamageKind.SKILL)
        self.assertEqual(len(self.cards(engine, "AI1")), before + 1)
        self.assertEqual(self.hp(engine, "AI1"), 4)
