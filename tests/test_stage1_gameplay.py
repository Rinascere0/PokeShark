from __future__ import annotations


import unittest


from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.ai import SimpleAI
from pokeshark.engine.observation import make_observation
from pokeshark.engine.stage1_match import (
    STAGE1_CARD_COUNT, STAGE1_HERO_IDS, create_stage1_match, resolve_roster,
)
from pokeshark.engine.state import ControlType, GamePhase, Visibility, assert_card_zone_invariant
from pokeshark.data.modes import Identity, MODE_BY_ID
from pokeshark.data.heroes import HERO_BY_ID


def make_engine(
    mode_id: str = "two_heroes",
    *,
    player_hero: str = "caocao",
    player_identity: Identity | None = None,
    all_ai: bool = False,
    seed: int = 20260924,
) -> GameEngine:
    roster = resolve_roster(
        mode_id=mode_id, player_hero_id=player_hero, seed=seed,
        player_identity=player_identity,
    )
    state = create_stage1_match(roster, human_player_ids=frozenset() if all_ai else frozenset({"P1"}))
    if state.mode_id == "two_heroes":
        # the mode's identity deal is random (斗地主); the scenes here are about the mechanics, not about it: the
        # seats of the AI are the landlord's, so a death of theirs brings no compensation ask and no early end,
        # and the one peasant is the person's own seat
        for player in state.players:
            player.identity = {"P1": "peasant", "AI1": "landlord", "AI2": "landlord"}[player.player_id]
            player.identity_public = True
    for player in state.players:
        player.seat_index = int(player.player_id.removeprefix("AI")) if player.player_id.startswith("AI") else 0
    state.players.sort(key=lambda player: player.seat_index)
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = 3
    return GameEngine(state)


class TakesTheNegate:
    """The person's seat at the harvest of c05: it takes ``card`` from the cards shown and plays it on ``target``'s harvest
    in the window of 无懈可击; at anything else it is the simple computer.  (Until 2026-12-16 the simple computer took the
    card shown first and so did both by itself; since #27 it takes the one worth most.)"""

    def __init__(self, card_id: str, target_id: str) -> None:
        self.card_id, self.target_id, self.computer = card_id, target_id, SimpleAI()

    def choose_action(self, view, actions):
        return self.computer.choose_action(view, actions)

    def choose_option(self, view, request):
        if request.kind == "harvest_pick":
            return f"take:{self.card_id}"
        if request.kind == "nullification" and dict(request.context).get("target_id") == self.target_id:
            return f"negate:{self.card_id}"
        return self.computer.choose_option(view, request)


class AnswersTheLord:
    """A hero of the kingdom the lord asks: it answers the call (护驾 with its 闪, 激将 with its 杀), whatever it is taken
    to be.  These two tests are for the engine's rule -- who is asked, whose card it counts as -- and stood on the
    computer's answering; since #30 a seat answers only a lord it is on the side of, and what a seat is dealt here is
    the deal's."""

    def __init__(self) -> None:
        self.computer = SimpleAI()

    def choose_action(self, view, actions):
        return self.computer.choose_action(view, actions)

    def choose_option(self, view, request):
        if request.kind in {"hujia", "jijiang"}:
            return next(option.choice_id for option in request.options if option.category in {"flash", "kill"})
        return self.computer.choose_option(view, request)


def _place(engine: GameEngine, kind_id: str, zone_id: str, *, owner_id: str | None = None,
           controller_id: str | None = None, visibility: Visibility = Visibility.OWNER_ONLY) -> str:
    card_id = next(
        card_id for card_id, card in engine.state.cards.items()
        if engine._definition(card_id).kind_id == kind_id and card.zone_id != zone_id
    )
    engine._move(card_id, zone_id, owner_id=owner_id, controller_id=controller_id, visibility=visibility)
    return card_id


def _hand(engine: GameEngine, player_id: str, kind_id: str) -> str:
    return _place(engine, kind_id, engine._player(player_id).hand_zone_id,
                  owner_id=player_id, controller_id=player_id)


def _equipment(engine: GameEngine, player_id: str, kind_id: str) -> str:
    return _place(engine, kind_id, engine._player(player_id).equipment_zone_id,
                  owner_id=player_id, controller_id=player_id, visibility=Visibility.PUBLIC)


def _hero(engine: GameEngine, player_id: str, hero_id: str) -> None:
    player = engine._player(player_id)
    player.hero_id = hero_id
    max_hp = HERO_BY_ID[hero_id].base_hp
    if engine.state.mode_id == "two_heroes" and player_id == "P1":
        max_hp += 1
    if player.identity == "lord":
        max_hp += MODE_BY_ID[engine.state.mode_id].lord_max_hp_delta
    player.max_hp = max_hp
    player.hp = max_hp


class Stage1SetupTests(unittest.TestCase):
    def test_p01_committed_rosters_cover_all_modes_and_hide_unpublished_roles(self) -> None:
        for mode_id in MODE_BY_ID:
            if mode_id == "arena":
                # 擂台 never draws a roster and never runs the stage-1 slice; its games are tests/test_shark_draft's
                continue
            with self.subTest(mode=mode_id):
                identity = Identity.LORD if MODE_BY_ID[mode_id].identity_counts else None
                first = resolve_roster(mode_id=mode_id, player_hero_id="caocao", seed=481516,
                                       player_identity=identity)
                second = resolve_roster(mode_id=mode_id, player_hero_id="caocao", seed=481516,
                                        player_identity=identity)
                self.assertEqual(first, second)
                self.assertEqual(first.player_hero_id, "caocao")
                self.assertEqual(len(first.hero_ids), MODE_BY_ID[mode_id].player_count)
                self.assertTrue(set(first.hero_ids) <= set(STAGE1_HERO_IDS))
                engine = GameEngine(create_stage1_match(first))
                p1 = engine._player("P1")
                self.assertEqual(p1.hero_id, "caocao")
                if identity is not None:
                    self.assertEqual(p1.identity, Identity.LORD.value)
                    self.assertTrue(p1.identity_public)
                    observed = make_observation(engine.state, "P1")
                    self.assertTrue(all(player.identity is None for player in observed.players if player.player_id != "P1"))
                assert_card_zone_invariant(engine.state)
        self.assertGreater(STAGE1_CARD_COUNT, 0)

    def test_three_hero_selection_methods_stay_inside_the_nine_hero_slice(self) -> None:
        from pokeshark.engine.random_stream import FixedSeedRandom
        from pokeshark.engine.stage1_match import random_hero_candidates

        candidates = random_hero_candidates(FixedSeedRandom(99))
        self.assertEqual(len(candidates), 3)
        self.assertEqual(len(set(candidates)), 3)
        self.assertTrue(set(candidates) <= set(STAGE1_HERO_IDS))


class Stage1ScenarioTests(unittest.TestCase):
    def test_r01_axe_payment_keeps_the_already_locked_kill_target(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_identity=Identity.LORD)
        _hero(engine, "AI2", "ganning")
        axe = _equipment(engine, "P1", "axe")
        horse = _equipment(engine, "P1", "chitu")
        kill = _hand(engine, "P1", "sha")
        target = engine._player("AI2")
        for card_id in tuple(engine._zone(target.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        _hand(engine, "AI2", "shan")
        cost = _hand(engine, "P1", "tao")
        self.assertEqual(engine._equipment_id("P1", "axe"), axe)
        before_distance = engine.distance("P1", "AI2")
        original_kill_targets = engine.kill_targets
        check_count = 0

        def count_target_checks(*args, **kwargs):
            nonlocal check_count
            check_count += 1
            return original_kill_targets(*args, **kwargs)

        engine.kill_targets = count_target_checks  # type: ignore[method-assign]

        engine.submit_action(ActionIntent("P1", card_id=kill, target_ids=("AI2",)))
        self.assertEqual(engine.pending_request.kind, "axe_payment")
        checks_at_lock = check_count
        engine.answer_prompt((f"discard:{horse}", f"discard:{cost}"))

        self.assertEqual(engine.distance("P1", "AI2"), before_distance + 1)
        self.assertEqual(engine._player("AI2").hp, 3)
        self.assertEqual(check_count, checks_at_lock)
        self.assertEqual(engine.state.cards[horse].zone_id, "discard_pile")
        self.assertEqual(engine.state.cards[axe].zone_id, "P1.equipment")
        self.assertEqual(engine.state.cards[kill].zone_id, "discard_pile")
        self.assertIsNone(engine.pending_request)

    def test_r02_fanjian_peach_stays_isolated_through_lethal_rescue_and_returns(self) -> None:
        engine = make_engine(player_hero="zhouyu")
        _hero(engine, "AI1", "ganning")
        source = engine._player("P1")
        for card_id in tuple(engine._zone(source.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        target = engine._player("AI1")
        target.hp = 1
        for card_id in tuple(engine._zone(target.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        peach = _hand(engine, "P1", "tao")

        engine._drive(engine._resolve_fanjian("P1", "AI1"))

        if engine.pending_request:
            self.assertEqual(engine.pending_request.kind, "rescue")
            self.assertFalse(any(option.category == "peach" for option in engine.pending_request.options))
            engine.answer_prompt("pass")

        self.assertFalse(target.alive)
        self.assertEqual(engine.state.cards[peach].zone_id, "P1.hand")
        self.assertTrue(any("展示牌处于隔离区" in item.text for item in engine.logs))
        self.assertTrue(any("展示牌退回周瑜手中" in item.text for item in engine.logs))
        self.assertNotIn("peach:" + peach, {item.choice_id for item in (engine.pending_request.options if engine.pending_request else ())})
        assert_card_zone_invariant(engine.state)

    def test_cao_cao_jianxiong_can_take_a_resolving_damage_card(self) -> None:
        engine = make_engine(player_hero="caocao")
        engine._player("P1").hp = 3
        damage_card = _place(engine, "sha", "resolving", visibility=Visibility.PUBLIC)
        engine._drive(engine._damage("AI1", "P1", 1, damage_card, damage_kind="测试"))

        self.assertEqual(engine.pending_request.kind, "jianxiong")
        engine.answer_prompt("take")

        self.assertEqual(engine._player("P1").hp, 2)
        self.assertEqual(engine.state.cards[damage_card].zone_id, "P1.hand")
        assert_card_zone_invariant(engine.state)

    def test_hujia_asks_wei_providers_and_uses_the_first_flash(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_identity=Identity.LORD)
        _hero(engine, "P1", "caocao")
        _hero(engine, "AI1", "simayi")
        engine.ai_by_player["AI1"] = AnswersTheLord()
        for card_id in tuple(engine._zone("AI1.hand").card_ids):
            engine._discard_card(card_id)
        flash = _hand(engine, "AI1", "shan")

        engine._drive(engine._ask_flash("P1", "AI4", None))
        self.assertEqual(engine.pending_request.kind, "flash")
        self.assertIn("hujia", {option.choice_id for option in engine.pending_request.options})
        engine.answer_prompt("hujia")

        self.assertEqual(engine.state.cards[flash].zone_id, "discard_pile")
        self.assertIsNone(engine.pending_request)

    def test_liubei_jijiang_uses_a_shu_provider_but_keeps_liubei_as_source(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_hero="liubei", player_identity=Identity.LORD)
        _hero(engine, "AI1", "guanyu")
        _hero(engine, "AI2", "ganning")
        engine.ai_by_player["AI1"] = AnswersTheLord()
        _equipment(engine, "P1", "axe")
        for card_id in tuple(engine._zone("AI1.hand").card_ids):
            engine._discard_card(card_id)
        for card_id in tuple(engine._zone("AI2.hand").card_ids):
            engine._discard_card(card_id)
        supplied_kill = _hand(engine, "AI1", "sha")
        action = next(action for action in engine.available_actions("P1")
                      if action.intent.skill_id == "jijiang" and action.intent.target_ids == ("AI2",))

        engine.submit_action(action.intent)

        self.assertEqual(engine._player("AI2").hp, 3)
        self.assertEqual(engine.state.cards[supplied_kill].zone_id, "discard_pile")
        self.assertTrue(any("伤害来源和奖惩归刘备" in item.text for item in engine.logs))
        assert_card_zone_invariant(engine.state)

    def test_liubei_rende_can_give_multiple_cards_and_heals_only_once(self) -> None:
        engine = make_engine(player_hero="liubei")
        player = engine._player("P1")
        player.hp = 2
        target = engine._player("AI1")
        before_target = len(engine._zone(target.hand_zone_id).card_ids)

        action = next(action for action in engine.available_actions("P1")
                      if action.intent.skill_id == "rende" and action.intent.target_ids == ("AI1",))
        engine.submit_action(action.intent)
        self.assertEqual(engine.pending_request.kind, "rende_cards")
        selected = tuple(option.choice_id for option in engine.pending_request.options[:2])
        engine.answer_prompt(selected)
        self.assertEqual(player.hp, 3)
        self.assertEqual(len(engine._zone(target.hand_zone_id).card_ids), before_target + 2)

        second_gift = next(action for action in engine.available_actions("P1")
                           if action.intent.skill_id == "rende" and action.intent.target_ids == ("AI1",))
        engine.submit_action(second_gift.intent)
        engine.answer_prompt(engine.pending_request.options[0].choice_id)
        self.assertEqual(player.hp, 3)
        self.assertEqual(len(engine._zone(target.hand_zone_id).card_ids), before_target + 3)

    def test_sun_quan_zhiheng_can_discard_hand_and_equipment_together(self) -> None:
        engine = make_engine(player_hero="sunquan")
        equipment = _equipment(engine, "P1", "qinglong_blade")
        hand_card = engine._zone("P1.hand").card_ids[0]
        draw_before = len(engine._zone("draw_pile").card_ids)
        action = next(action for action in engine.available_actions("P1") if action.intent.skill_id == "zhiheng")

        engine.submit_action(action.intent)
        self.assertEqual(engine.pending_request.kind, "zhiheng_cards")
        options_by_card = {option.value: option.choice_id for option in engine.pending_request.options}
        engine.answer_prompt((options_by_card[equipment], options_by_card[hand_card]))

        self.assertEqual(engine.state.cards[equipment].zone_id, "discard_pile")
        self.assertEqual(engine.state.cards[hand_card].zone_id, "discard_pile")
        self.assertEqual(len(engine._zone("draw_pile").card_ids), draw_before - 2)
        self.assertFalse(any(item.intent.skill_id == "zhiheng" for item in engine.available_actions("P1")))
        assert_card_zone_invariant(engine.state)

    def test_sun_quan_jiuyuan_adds_one_for_a_wu_rescuer_saving_the_lord(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_hero="sunquan",
                             player_identity=Identity.LORD)
        _hero(engine, "AI1", "ganning")
        engine._player("AI1").identity = Identity.LOYALIST.value
        engine._player("AI1").identity_public = True
        engine._player("P1").hp = -1
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        for card_id in tuple(engine._zone("AI1.hand").card_ids):
            engine._discard_card(card_id)
        peach = _hand(engine, "AI1", "tao")

        engine._drive(engine._rescue("P1"))

        self.assertEqual(engine._player("P1").hp, 1)
        self.assertEqual(engine.state.cards[peach].zone_id, "discard_pile")
        self.assertTrue(any("回复2点体力" in item.text for item in engine.logs))

    def test_simayi_fankui_can_take_a_random_hidden_card(self) -> None:
        engine = make_engine(player_hero="simayi")
        engine._player("P1").hp = 3
        source = engine._player("AI1")
        for card_id in tuple(engine._zone(source.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        hidden_card = _hand(engine, "AI1", "tao")
        engine._drive(engine._damage("AI1", "P1", 1, None, damage_kind="测试"))

        self.assertEqual(engine.pending_request.kind, "fankui")
        engine.answer_prompt("take_random_hand")

        self.assertEqual(engine.state.cards[hidden_card].zone_id, "P1.hand")
        self.assertEqual(engine._player("P1").hp, 2)
        assert_card_zone_invariant(engine.state)

    def test_simayi_guicai_replaces_a_judgment_with_a_hand_card(self) -> None:
        engine = make_engine(player_hero="simayi")
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        replacement = _hand(engine, "P1", "tao")
        engine._drive(engine._judge("AI1", "测试"))

        self.assertEqual(engine.pending_request.kind, "guicai")
        original = next(card_id for card_id in engine._zone("resolving").card_ids if card_id != replacement)
        engine.answer_prompt(f"replace:{replacement}")

        self.assertEqual(engine.state.cards[original].zone_id, "discard_pile")
        self.assertEqual(engine.state.cards[replacement].zone_id, "resolving")
        self.assertTrue(any("最终判定牌" in item.text for item in engine.logs))

    def test_xiahoudun_ganglie_can_damage_the_damage_source(self) -> None:
        engine = make_engine(player_hero="liubei")
        _hero(engine, "AI1", "xiahoudun")
        engine._player("AI1").control = ControlType.HUMAN
        engine._player("P1").hp = 4
        for player in engine.state.players:
            if player.player_id not in {"P1", "AI1"}:
                for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                    engine._discard_card(card_id)
        draw = engine._zone("draw_pile")
        spade = next(card_id for card_id in draw.card_ids if engine._definition(card_id).suit.value == "spades")
        draw.card_ids.remove(spade)
        draw.card_ids.insert(0, spade)

        engine._drive(engine._damage("P1", "AI1", 1, None, damage_kind="测试"))
        self.assertEqual(engine.pending_request.kind, "ganglie_trigger")
        engine.answer_prompt("yes")
        self.assertEqual(engine.pending_request.kind, "ganglie")
        engine.answer_prompt("damage")

        self.assertEqual(engine._player("AI1").hp, 3)
        self.assertEqual(engine._player("P1").hp, 3)
        assert_card_zone_invariant(engine.state)

    def test_zhangfei_paoxiao_removes_the_per_turn_kill_limit(self) -> None:
        engine = make_engine(player_hero="zhangfei")
        engine._kill_uses["P1"] = 4
        self.assertTrue(engine._can_use_kill("P1"))
        _hero(engine, "P1", "guanyu")
        self.assertFalse(engine._can_use_kill("P1"))

    def test_zhouyu_yingzi_adds_one_card_to_the_normal_draw(self) -> None:
        engine = make_engine(player_hero="zhouyu")
        before = len(engine._zone("P1.hand").card_ids)
        engine.start()
        self.assertEqual(engine.pending_request.kind, "yingzi")
        engine.answer_prompt("yes")

        self.assertEqual(len(engine._zone("P1.hand").card_ids), before + 3)
        self.assertEqual(engine.state.phase, GamePhase.PLAY)

    def test_guanyu_wusheng_uses_a_red_card_as_sha(self) -> None:
        engine = make_engine(player_hero="guanyu")
        target = engine._player("AI1")
        _hero(engine, "AI1", "ganning")
        for card_id in tuple(engine._zone(target.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        red_card = _hand(engine, "P1", "tao")
        action = next(action for action in engine.available_actions("P1")
                      if action.intent.skill_id == "wusheng" and action.intent.cost_card_ids == (red_card,))

        engine.submit_action(action.intent)

        self.assertEqual(target.hp, 3)
        self.assertEqual(engine.state.cards[red_card].zone_id, "discard_pile")

    def test_wusheng_does_not_use_a_paid_minus_one_horse_for_range(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_hero="guanyu",
                             player_identity=Identity.LORD)
        _equipment(engine, "P1", "chitu")
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        for card_id in tuple(engine._zone("AI2.hand").card_ids):
            engine._discard_card(card_id)
        chitu = engine._equipment_id("P1", "chitu")

        self.assertEqual(engine.distance("P1", "AI2"), 1)
        self.assertNotIn("AI2", engine.kill_targets("P1", cost_card_ids=(chitu,)))

    def test_ganning_qixi_uses_black_card_to_remove_equipment(self) -> None:
        engine = make_engine(player_hero="ganning")
        target = engine._player("AI1")
        _hero(engine, "AI1", "caocao")
        for card_id in tuple(engine._zone(target.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        horse = _equipment(engine, "AI1", "chitu")
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        black_card = _hand(engine, "P1", "sha")
        self.assertEqual(engine._color(black_card), "black")
        action = next(action for action in engine.available_actions("P1")
                      if action.intent.skill_id == "qixi" and action.intent.target_ids == ("AI1",))

        engine.submit_action(action.intent)
        self.assertEqual(engine.pending_request.kind, "dismantle_area")
        engine.answer_prompt("equipment")

        self.assertEqual(engine.state.cards[black_card].zone_id, "discard_pile")
        self.assertEqual(engine.state.cards[horse].zone_id, "discard_pile")
        assert_card_zone_invariant(engine.state)

    def test_c03_same_rescuer_can_play_repeated_peaches_until_above_zero(self) -> None:
        engine = make_engine()
        p1 = engine._player("P1")
        p1.hp = -1
        peaches = (_hand(engine, "P1", "tao"), _hand(engine, "P1", "tao"))
        engine._drive(engine._rescue("P1"))

        self.assertEqual(engine.pending_request.kind, "rescue")
        first = next(option.choice_id for option in engine.pending_request.options if option.value == peaches[0])
        engine.answer_prompt(first)
        self.assertEqual(p1.hp, 0)
        self.assertEqual(engine.pending_request.kind, "rescue")
        second = next(option.choice_id for option in engine.pending_request.options if option.value == peaches[1])
        engine.answer_prompt(second)

        self.assertEqual(p1.hp, 1)
        self.assertTrue(all(engine.state.cards[card_id].zone_id == "discard_pile" for card_id in peaches))
        self.assertIsNone(engine.pending_request)

    def test_c04_short_draw_fails_before_moving_any_requested_card(self) -> None:
        engine = make_engine()
        draw = engine._zone("draw_pile")
        self.assertGreater(len(draw.card_ids), 2)
        keep = draw.card_ids[0]
        for card_id in tuple(draw.card_ids[1:]):
            engine._move(card_id, "P1.hand", owner_id="P1", controller_id="P1", visibility=Visibility.OWNER_ONLY)
        before = tuple(draw.card_ids)

        result = engine._draw_cards(2, "C-04测试")

        self.assertIsNone(result)
        self.assertEqual(tuple(draw.card_ids), before)
        self.assertEqual(draw.card_ids, [keep])
        self.assertEqual(engine.state.result, "draw")
        assert_card_zone_invariant(engine.state)

    def test_c04_recycles_discard_before_a_full_exact_size_draw(self) -> None:
        engine = make_engine()
        draw = engine._zone("draw_pile")
        discard = engine._zone("discard_pile")
        all_cards = tuple(draw.card_ids)
        draw.card_ids.clear()
        for index, card_id in enumerate(all_cards):
            if index < 2:
                engine._move(card_id, discard.zone_id, owner_id=None,
                             controller_id=None, visibility=Visibility.PUBLIC)
            else:
                engine._move(card_id, "P1.hand", owner_id="P1", controller_id="P1",
                             visibility=Visibility.OWNER_ONLY)

        drawn = engine._draw_cards(2, "C-04精确数量测试")

        self.assertIsNotNone(drawn)
        self.assertEqual(len(drawn), 2)
        self.assertEqual(draw.card_ids, [])
        self.assertEqual(discard.card_ids, [])
        self.assertEqual(set(drawn), set(engine._zone("resolving").card_ids))
        assert_card_zone_invariant(engine.state)

    def test_c05_harvest_has_a_separate_nullification_window_for_each_target(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_hero="caocao",
                             player_identity=Identity.LORD, all_ai=True)
        _hero(engine, "AI1", "liubei")
        _hero(engine, "AI2", "simayi")
        _hero(engine, "AI3", "ganning")
        _hero(engine, "AI4", "xiahoudun")
        for player_id, identity in (("P1", "lord"), ("AI1", "loyalist"), ("AI2", "rebel"),
                                    ("AI3", "rebel"), ("AI4", "turncoat")):
            engine._player(player_id).identity = identity
        for player in engine.state.players:
            player.identity_public = player.player_id in {"P1", "AI1", "AI2"}
            for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                engine._discard_card(card_id)
        negate = next(card_id for card_id in engine._zone("draw_pile").card_ids
                      if engine._definition(card_id).kind_id == "negate")
        engine._zone("draw_pile").card_ids.remove(negate)
        engine._zone("draw_pile").card_ids.insert(0, negate)
        harvest = _place(engine, "harvest", "resolving", visibility=Visibility.PUBLIC)
        engine.state.current_player_id = "P1"
        # the lord takes the 无懈可击 that is shown and plays it on the rebel's harvest: said here, not left to the computer
        engine.ai_by_player["P1"] = TakesTheNegate(negate, "AI2")

        engine._drive(engine._resolve_harvest("P1", harvest))
        engine._discard_card(harvest)

        self.assertEqual(engine.state.cards[negate].zone_id, "discard_pile")
        target_name = engine._hero_name(engine._player("AI2"))
        source_name = engine._hero_name(engine._player("P1"))
        self.assertTrue(any(source_name + "从五谷丰登中取得一张牌" in item.text for item in engine.logs))
        self.assertTrue(any(target_name + "的五谷目标被无懈" in item.text for item in engine.logs))
        pick_events = [item for item in engine.logs if "从五谷丰登中取得一张牌" in item.text]
        self.assertEqual(len(pick_events), 4)
        assert_card_zone_invariant(engine.state)

    def test_c06_locked_qinglong_followup_can_continue_against_out_of_range_actual_target(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_hero="zhangfei",
                             player_identity=Identity.LORD)
        _hero(engine, "AI2", "ganning")
        _equipment(engine, "P1", "qinglong_blade")
        for card_id in tuple(engine._zone("P1.hand").card_ids):
            engine._discard_card(card_id)
        target = engine._player("AI2")
        for card_id in tuple(engine._zone(target.hand_zone_id).card_ids):
            engine._discard_card(card_id)
        _hand(engine, "AI2", "shan")
        _hand(engine, "AI2", "shan")
        initial_kill = _place(engine, "sha", "resolving", visibility=Visibility.PUBLIC)
        followup_kill = _hand(engine, "P1", "sha")
        engine.distance = lambda _source, _target, **_kwargs: 4  # type: ignore[method-assign]

        engine._drive(engine._resolve_kill("P1", "AI2", initial_kill, active_play=True))
        self.assertEqual(engine.pending_request.kind, "qinglong_followup")
        self.assertGreater(engine.distance("P1", "AI2"), engine.attack_range("P1"))
        engine.answer_prompt(f"continue:{followup_kill}")
        engine._discard_card(initial_kill)

        self.assertEqual(target.hp, target.max_hp)
        self.assertTrue(any("继续使用【杀】；此为同一追杀链" in item.text for item in engine.logs))
        self.assertTrue(all(engine.state.cards[item].zone_id == "discard_pile" for item in (initial_kill, followup_kill)))
        self.assertIsNone(engine.pending_request)
        assert_card_zone_invariant(engine.state)


class Stage1ModeLoopTests(unittest.TestCase):

    def test_simple_ai_can_complete_a_match_in_each_mode(self) -> None:
        for mode_id in MODE_BY_ID:
            if mode_id == "arena":
                # 擂台 never draws a roster and never runs the stage-1 slice; its games are tests/test_shark_draft's
                continue
            with self.subTest(mode=mode_id):
                identity = Identity.LORD if MODE_BY_ID[mode_id].identity_counts else None
                roster = resolve_roster(mode_id=mode_id, player_hero_id="caocao", seed=20260924,
                                        player_identity=identity)
                state = create_stage1_match(roster, human_player_ids=frozenset())
                engine = GameEngine(state)

                engine.start()

                self.assertTrue(engine.finished)
                self.assertIsNotNone(engine.state.result)
                self.assertEqual(engine.state.phase, GamePhase.END)
                assert_card_zone_invariant(engine.state)

    def test_spectator_reveals_do_not_change_ai_observation(self) -> None:
        engine = make_engine(mode_id="five_player_identity", player_identity=Identity.REBEL)
        before = engine.observation_for("AI1")

        engine.reveal_identities_for_spectator()
        engine.reveal_hands_for_spectator()

        self.assertEqual(engine.observation_for("AI1"), before)