"""The rules of the 军争 deck (2026-12-23, the user's word): its 52 cards as the user's table has them, what each
new card does, what the computer makes of them and the two cues a page shows.

The user's words of the round: 雷杀 and 闪电 deal thunder damage, 火杀 and 火攻 fire damage.  The rest is the
expansion's standard rules, written in ``docs/RULES_CORE.md`` (section 5, item 16).

The expected values here are what a probe printed in these scenes (the probe is kept in the round's folder, not in
the suite).  A scene is made by hand: the person is 孙权 and holds what the scene needs, the other seats are 关羽,
张飞, 赵云 and 吕蒙 with nothing, and the computer's seats pass wherever they are asked.
"""
from __future__ import annotations

import unittest

import pokeshark.presenter as presenter
from pokeshark.data.cards import CARD_DEFINITIONS, CARD_KIND_BY_NAME, Edition, KILL_NATURE, Suit, is_kill_kind
from pokeshark.data.modes import Difficulty, Identity
from pokeshark.engine import ai, ai_cards
from pokeshark.engine.actions import ChoiceOption
from pokeshark.engine.ai_beliefs import simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, NEVER, card_score, kill_value
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.skills.kit import AIMED_TRICKS, seats_at_most
from pokeshark.engine.state import Visibility
from pokeshark.table import PLAY, PROMPT, Refused, Table, TableSetup
from tests import frozen_ai, skill_case as sc
from tests import test_ai_answers as answers, test_ai_identity as identities
from tests.skill_case import Router
from tests.test_ai_cards import all_policies, card_of, chosen, five, play, set_players
from tests.test_ai_skills import seated
from tests.test_stage2_rules import (RouteAI, action, choose, make_engine, put_equipment, put_hand, run_generator,
                                     set_hero, submit)

OTHERS = ("guanyu", "zhangfei", "zhaoyun", "lvmeng")
"""The other seats of a scene, in the order of their ids: 关羽 (武圣 alone, nothing here is its), 张飞, 赵云, 吕蒙."""

THE_USERS_TABLE = {
    "火杀": "♥4、♥7、♥10、♦4、♦5",
    "雷杀": "♠4、♠5、♠6、♠7、♠8、♣5、♣6、♣7、♣8",
    "闪": "♥8、♥9、♥J、♥Q、♦6、♦7、♦8、♦10、♦J",
    "桃": "♥5、♥6、♦2、♦3",
    "酒": "♠3、♠9、♣3、♣9、♦9",
    "兵粮寸断": "♠10、♣4",
    "火攻": "♥2、♥3、♦Q",
    "铁索连环": "♠J、♠Q、♣10、♣J、♣Q、♣K",
    "无懈可击": "♥A、♥K、♠K",
    "古锭刀": "♠A",
    "朱雀羽扇": "♦A",
    "白银狮子": "♣A",
    "藤甲": "♠2、♣2",
    "骅骝": "♦K",
}
"""The table the user gave on 2026-12-23 (52 cards: 基本牌 32, 锦囊牌 14, 装备牌 6), as it was pasted."""

SIGNS = {"spades": "♠", "hearts": "♥", "clubs": "♣", "diamonds": "♦"}


# ---- scenes -------------------------------------------------------------------------------------------------------


def scene(mode: str = "two_heroes", hero: str = "sunquan", *, seed: int = 20260925) -> GameEngine:
    """The play phase of ``P1`` (``hero``, the lord in five players); the other seats are ``OTHERS``; nobody holds
    anything; the computer's seats pass wherever they are asked."""
    engine = make_engine(mode, hero, identity=Identity.LORD if mode == "five_player_identity" else None, seed=seed)
    others = iter(OTHERS)
    for player in engine.state.players:
        if player.player_id != "P1":
            set_hero(engine, player.player_id, next(others))
        for zone_id in (player.hand_zone_id, player.equipment_zone_id):
            for card_id in tuple(engine._zone(zone_id).card_ids):
                engine._discard_card(card_id)
    engine.ai = RouteAI(lambda _view, _request: None)
    return engine


def five_chained(engine: GameEngine) -> None:
    """关羽 (AI1) and 赵云 (AI3) are chained by one 【铁索连环】 of the person's."""
    chain = put_hand(engine, "P1", "iron_chain")
    both = next(a.intent for a in engine.available_actions("P1")
                if a.intent.card_id == chain and set(a.intent.target_ids) == {"AI1", "AI3"})
    submit(engine, both)


def said(engine: GameEngine, since: int) -> list[str]:
    return [log.text for log in engine.logs[since:]]


def dealt_by(engine: GameEngine, play) -> list[str]:
    """What the damages of ``play()`` were dealt as, in order -- ``seat:amount:nature:kind`` -- read off the engine's
    inner damage (a spy that changes nothing)."""
    seen: list[str] = []
    inner = GameEngine._damage_inner

    def spy(self, source_id, target_id, amount, card_id, damage_kind, nature="normal", skill=None, **how):
        seen.append(f"{target_id}:{amount}:{nature}:{damage_kind.value}")
        return inner(self, source_id, target_id, amount, card_id, damage_kind, nature, skill, **how)

    GameEngine._damage_inner = spy
    try:
        play()
    finally:
        GameEngine._damage_inner = inner
    return seen


def chained(engine: GameEngine) -> list[str]:
    return sorted(player.player_id for player in engine.state.players if engine.in_state(player.player_id, "chained"))


def hp(engine: GameEngine, *seats: str) -> tuple:
    return tuple(engine._player(seat).hp for seat in seats)


def full(engine: GameEngine, *seats: str) -> None:
    for seat in seats:
        engine._player(seat).hp = engine._player(seat).max_hp


def blow(engine: GameEngine, source: str, target: str, amount: int, nature: str | None = None) -> None:
    """A blow with no card behind it (a skill's) is dealt, and what it starts is settled."""
    if nature is None:
        run_generator(engine, engine._damage(source, target, amount, None, damage_kind=DamageKind.SKILL))
    else:
        run_generator(engine, engine._damage(source, target, amount, None, damage_kind=DamageKind.SKILL, nature=nature))


# ---- the deck -----------------------------------------------------------------------------------------------------


class TheDeckTests(unittest.TestCase):

    def test_the_52_cards_are_the_users_table(self) -> None:
        have: dict[str, list[str]] = {}
        for card in CARD_DEFINITIONS:
            if card.edition is Edition.CONTENTION:
                have.setdefault(card.name, []).append(SIGNS[card.suit.value] + card.rank)
        self.assertEqual(sorted(have), sorted(THE_USERS_TABLE))
        self.assertEqual(sum(len(cards) for cards in have.values()), 52)
        for name, printed in THE_USERS_TABLE.items():
            self.assertEqual(sorted(have[name]), sorted(printed.split("、")), name)

    def test_one_card_of_each_suit_and_rank_joined_a_deck_of_160(self) -> None:
        new = [card for card in CARD_DEFINITIONS if card.edition is Edition.CONTENTION]
        self.assertEqual(len(new), 52)
        self.assertEqual(len({card.definition_id for card in new}), 52)
        self.assertEqual(len({(card.suit, card.rank) for card in new}), 52)      # a full bridge of its own
        ranks = {card.rank for card in new if card.suit is Suit.SPADES}
        self.assertEqual(len(ranks), 13)
        self.assertEqual(len(CARD_DEFINITIONS), 160)
        self.assertEqual({card.definition_id.split("_")[-2] for card in new}, {"contention"})

    def test_the_new_equipment_is_of_its_slot_and_the_two_new_kills_are_kills(self) -> None:
        kinds = {name: CARD_KIND_BY_NAME[name] for name in THE_USERS_TABLE}
        self.assertEqual({name: kind.kind_id for name, kind in kinds.items()}, {
            "火杀": "sha_fire", "雷杀": "sha_thunder", "闪": "shan", "桃": "tao", "酒": "jiu", "兵粮寸断": "bingliang",
            "火攻": "fire_attack", "铁索连环": "iron_chain", "无懈可击": "negate", "古锭刀": "guzhu_dao",
            "朱雀羽扇": "zhuque_fan", "白银狮子": "baiyin_lion", "藤甲": "tengjia", "骅骝": "hualiu",
        })
        # (category, subtype, reach)
        self.assertEqual({name: (kinds[name].category.value, kinds[name].subtype, kinds[name].reach)
                          for name in ("古锭刀", "朱雀羽扇", "白银狮子", "藤甲", "骅骝")}, {
            "古锭刀": ("equipment", "weapon", 2), "朱雀羽扇": ("equipment", "weapon", 4),
            "白银狮子": ("equipment", "armor", None), "藤甲": ("equipment", "armor", None),
            "骅骝": ("equipment", "horse_plus_one", None),
        })
        self.assertEqual({name: (kinds[name].category.value, kinds[name].subtype) for name in
                          ("火杀", "雷杀", "闪", "桃", "酒", "兵粮寸断", "火攻", "铁索连环", "无懈可击")}, {
            "火杀": ("basic", None), "雷杀": ("basic", None), "闪": ("basic", None), "桃": ("basic", None),
            "酒": ("basic", None), "兵粮寸断": ("trick", None), "火攻": ("trick", None), "铁索连环": ("trick", None),
            "无懈可击": ("trick", "immediate"),
        })
        self.assertEqual(KILL_NATURE, {"sha_fire": "fire", "sha_thunder": "thunder"})
        self.assertEqual({name for name, kind in kinds.items() if is_kill_kind(kind.kind_id)}, {"火杀", "雷杀"})


# ---- 酒 -----------------------------------------------------------------------------------------------------------


class JiuTests(unittest.TestCase):

    def test_the_kill_after_a_drink_deals_one_more_and_the_drink_is_spent_by_it(self) -> None:
        engine = scene()
        jiu, sha = put_hand(engine, "P1", "jiu"), put_hand(engine, "P1", "sha")
        full(engine, "AI1")
        submit(engine, action(engine, kind_id="jiu"))
        self.assertEqual((len(engine._zone("P1.hand").card_ids), "P1" in engine._drunk, engine._jiu_spent("P1"),
                          [a.action_id for a in engine.available_actions("P1") if a.intent.card_id == sha]),
                         (1, True, True, [f"play:kill:{sha}:AI1", f"play:kill:{sha}:AI2"]))
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=sha)))
        self.assertEqual((hp(engine, "AI1"), seen), ((2,), ["AI1:2:normal:kill"]))
        self.assertEqual(said(engine, mark), [
            "孙权使用【杀】。", "孙权喝过的【酒】发作，此【杀】伤害+1。", "【杀】已锁定关羽为实际目标。",
            "关羽受到孙权造成的2点杀伤害，体力降至2。",
        ])
        self.assertEqual(sorted(engine._drunk), [])
        put_hand(engine, "P1", "jiu")                       # another drink in the same play phase: not offered
        self.assertEqual([a.action_id for a in engine.available_actions("P1") if "jiu" in a.action_id], [])
        self.assertEqual((engine.state.cards[jiu].zone_id, engine.state.cards[sha].zone_id),
                         ("discard_pile", "discard_pile"))

    def test_a_drink_is_spent_by_a_kill_that_is_dodged(self) -> None:
        engine = scene()
        put_hand(engine, "P1", "jiu")
        first, second = put_hand(engine, "P1", "sha"), put_hand(engine, "P1", "sha")
        full(engine, "AI1")
        put_hand(engine, "AI1", "shan")
        put_equipment(engine, "P1", "crossbow")             # the second 杀 of the phase is legal
        engine.ai = RouteAI(lambda _view, request: choose(request, "flash") if request.kind == "flash" else None)
        submit(engine, action(engine, kind_id="jiu"))
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=first))
        self.assertEqual((hp(engine, "AI1"), "P1" in engine._drunk), ((4,), False))
        submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=second))
        self.assertEqual(hp(engine, "AI1"), (3,))
        self.assertEqual(said(engine, mark), [
            "孙权使用【杀】。", "孙权喝过的【酒】发作，此【杀】伤害+1。", "【杀】已锁定关羽为实际目标。",
            "关羽打出或视为打出【闪】。", "孙权使用【杀】。", "【杀】已锁定关羽为实际目标。",
            "关羽受到孙权造成的1点杀伤害，体力降至3。",
        ])

    def test_one_drink_strengthens_every_target_of_the_one_kill_it_is_spent_on(self) -> None:
        engine = scene()
        put_hand(engine, "P1", "jiu")
        sha = put_hand(engine, "P1", "sha")
        put_equipment(engine, "P1", "halberd")              # the 杀 is the last card of the hand: two targets
        full(engine, "AI1", "AI2")
        submit(engine, action(engine, kind_id="jiu"))
        mark = len(engine.logs)
        asked: list[str] = []
        submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=sha),
               lambda request: asked.append(request.kind)
               or tuple(option.choice_id for option in request.options if option.category == "target"))
        self.assertEqual((hp(engine, "AI1", "AI2"), asked), ((2, 2), ["halberd_targets"]))
        self.assertEqual(said(engine, mark), [
            "方天画戟锁定2名目标，按行动顺序结算。", "孙权使用【杀】。", "孙权喝过的【酒】发作，此【杀】伤害+1。",
            "【杀】已锁定关羽为实际目标。", "关羽受到孙权造成的2点杀伤害，体力降至2。",
            "【杀】已锁定张飞为实际目标。", "张飞受到孙权造成的2点杀伤害，体力降至2。",
        ])

    def test_what_is_left_of_a_drink_goes_with_the_turn(self) -> None:
        engine = scene()
        put_hand(engine, "P1", "jiu")
        put_hand(engine, "P1", "sha")
        submit(engine, action(engine, kind_id="jiu"))
        before = sorted(engine._drunk)
        engine._end_turn(engine._player("P1"))
        self.assertEqual((before, sorted(engine._drunk)), (["P1"], []))

    def test_one_drink_a_play_phase(self) -> None:
        engine = scene()
        put_hand(engine, "P1", "jiu")
        left = put_hand(engine, "P1", "jiu")
        submit(engine, action(engine, kind_id="jiu"))
        same = [a.action_id for a in engine.available_actions("P1") if "jiu" in a.action_id]
        serial, engine._play_serial = engine._play_serial, engine._play_serial + 1     # a play phase more opens
        self.assertEqual((same, serial, [a.action_id for a in engine.available_actions("P1") if "jiu" in a.action_id]),
                         ([], 0, [f"play:jiu:{left}"]))

    def test_a_drink_saves_its_own_dying_hour_as_a_peach_and_nobody_elses(self) -> None:
        engine = scene()
        jiu = put_hand(engine, "P1", "jiu")
        put_hand(engine, "P1", "sha")
        engine._player("P1").hp = 0
        engine.ai = RouteAI(lambda _view, _request: "pass")
        asked: list[tuple] = []
        mark = len(engine.logs)
        run_generator(engine, engine._rescue("P1"),
                      lambda request: asked.append((request.player_id, request.kind,
                                                    [option.choice_id for option in request.options])) or f"jiu:{jiu}")
        self.assertEqual((hp(engine, "P1"), engine._player("P1").alive, asked),
                         ((1,), True, [("P1", "rescue", ["pass", f"jiu:{jiu}"])]))
        self.assertEqual(said(engine, mark), ["孙权回复1点体力，当前1/4。", "孙权对自己使用【酒】，当作【桃】脱离濒死。"])
        # another seat dying: the person's 【酒】 is no rescue for it, the 桃 is
        other = scene()
        put_hand(other, "P1", "jiu")
        tao = put_hand(other, "P1", "tao")
        other._player("AI1").hp = 0
        asked = []
        mark = len(other.logs)
        run_generator(other, other._rescue("AI1"),
                      lambda request: asked.append((request.player_id, [option.choice_id for option in request.options]))
                      or "pass")
        self.assertEqual(asked, [("P1", ["pass", f"peach:{tao}"])])
        self.assertEqual(said(other, mark), [])


# ---- 火攻 ---------------------------------------------------------------------------------------------------------


SPARE_KIND = {"hearts": "shan", "diamonds": "jiu", "spades": "jiu", "clubs": "jiu"}
"""A kind the deck has of each suit, for the card the user of the trick pays with: there is no hearts 酒
(the deck's four are ♠3 ♠9 ♣3 ♦9)."""


def fire_scene(*, armour: bool = False, fire_suit: str = "diamonds", shown_suit: str = "hearts",
               shown_kind: str = "tao", pay: bool = True, pay_suit: str | None = None):
    """A 火攻 of the person at 关羽, who shows ``shown_kind`` of ``shown_suit``; the person holds one card of the
    same suit to pay with, where ``pay`` (2026-12-25: the trick's flow asks the user of it for that card)."""
    engine = scene()
    fire = put_hand(engine, "P1", "fire_attack", suit=fire_suit)
    shown = put_hand(engine, "AI1", shown_kind, suit=shown_suit)
    if armour:
        put_equipment(engine, "AI1", "tengjia")
    full(engine, "AI1")
    spare = put_hand(engine, "P1", SPARE_KIND[pay_suit or shown_suit], suit=pay_suit or shown_suit) if pay else None
    engine.ai = RouteAI(lambda _view, request: f"show:{shown}" if request.kind == "fire_attack_show" else None)
    return engine, fire, shown, spare


def pays(request):
    """The person pays: the first card the ask offers."""
    return next(option.choice_id for option in request.options if option.category == "discard")


class FireAttackTests(unittest.TestCase):

    def test_a_card_of_the_suit_shown_thrown_deals_one_fire_damage(self) -> None:
        engine, fire, shown, spare = fire_scene()
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire),
                                               choose=pays))
        self.assertEqual((hp(engine, "AI1"), seen), ((3,), ["AI1:1:fire:fire_attack"]))
        self.assertEqual(said(engine, mark), [
            "孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。",
            "孙权弃置【闪】，关羽受到1点火焰伤害。", "关羽受到孙权造成的1点火属性火攻伤害，体力降至3。",
        ])
        # the card shown is back its holder's own: in the hand, seen by its holder alone; the card paid and the
        # trick are in the discard pile
        self.assertEqual((engine.state.cards[shown].zone_id, engine.state.cards[shown].visibility),
                         ("AI1.hand", Visibility.OWNER_ONLY))
        self.assertEqual((engine.state.cards[spare].zone_id, engine.state.cards[fire].zone_id),
                         ("discard_pile", "discard_pile"))

    def test_the_user_who_declines_deals_nothing(self) -> None:
        """Without the discard there is no effect (2026-12-25, the user's word: 否则无后续效果).  On the old flow,
        where the damage read the trick's own suit and no discard was asked, this deals the damage."""
        engine, fire, shown, spare = fire_scene()
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire),
                                               choose=lambda request: "pass"))
        self.assertEqual((hp(engine, "AI1"), seen), ((4,), []))
        self.assertEqual(said(engine, mark), [
            "孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。",
            "孙权没有弃置红桃♥的手牌，【火攻】没有效果。",
        ])
        self.assertEqual((engine.state.cards[spare].zone_id, engine.state.cards[fire].zone_id),
                         ("P1.hand", "discard_pile"))
        self.assertEqual((engine.state.cards[shown].zone_id, engine.state.cards[shown].visibility),
                         ("AI1.hand", Visibility.OWNER_ONLY))

    def test_without_a_card_of_the_suit_shown_there_is_no_ask_and_no_damage(self) -> None:
        engine, fire, shown, _spare = fire_scene(pay=False, fire_suit="hearts")
        asked = []
        engine.ai = RouteAI(lambda _view, request: asked.append(request.kind)
                            or (f"show:{shown}" if request.kind == "fire_attack_show" else None))
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire),
                                               choose=lambda request: asked.append(("P1", request.kind))))
        self.assertEqual((hp(engine, "AI1"), seen), ((4,), []))
        self.assertEqual(asked, ["fire_attack_show"])          # only the target was asked: nobody asked the person
        self.assertEqual(said(engine, mark), [
            "孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。",
            "孙权没有红桃♥的手牌，【火攻】没有效果。",
        ])

    def test_its_fire_damage_is_one_more_at_the_vine_armour(self) -> None:
        engine, fire, _shown, _spare = fire_scene(armour=True)
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire), choose=pays)
        self.assertEqual(hp(engine, "AI1"), (2,))
        self.assertEqual(said(engine, mark), [
            "孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。",
            "孙权弃置【闪】，关羽受到1点火焰伤害。", "藤甲使关羽受到的火焰伤害+1。",
            "关羽受到孙权造成的2点火属性火攻伤害，体力降至2。",
        ])

    def test_it_names_the_seats_with_hand_cards_only_and_a_hand_emptied_by_then_does_nothing(self) -> None:
        engine = scene("five_player_identity")
        fire = put_hand(engine, "P1", "fire_attack")
        put_hand(engine, "AI1", "sha")
        put_hand(engine, "AI2", "shan")
        put_hand(engine, "AI4", "tao")
        offered = [a.intent.target_ids for a in engine.available_actions("P1") if a.intent.card_id == fire]
        self.assertEqual(offered, [("AI1",), ("AI2",), ("AI4",)])
        full(engine, "AI1")
        for card_id in tuple(engine._zone("AI1.hand").card_ids):
            engine._discard_card(card_id)
        mark = len(engine.logs)
        run_generator(engine, engine._resolve_fire_attack("P1", "AI1", fire))
        self.assertEqual((hp(engine, "AI1"), said(engine, mark)), ((4,), ["关羽没有手牌，【火攻】没有效果。"]))


# ---- 兵粮寸断 -----------------------------------------------------------------------------------------------------


class SupplyCutTests(unittest.TestCase):

    def test_it_names_a_seat_within_one_and_a_horse_of_its_makes_it_further(self) -> None:
        engine = scene("five_player_identity")
        card = put_hand(engine, "P1", "bingliang")
        dist = [engine.distance("P1", seat) for seat in ("AI1", "AI2", "AI3", "AI4")]
        offered = sorted(seat for a in engine.available_actions("P1") if a.intent.card_id == card
                         for seat in a.intent.target_ids)
        put_equipment(engine, "AI1", "hualiu")              # a +1 horse of the target: one further
        with_horse = sorted(seat for a in engine.available_actions("P1") if a.intent.card_id == card
                            for seat in a.intent.target_ids)
        self.assertEqual((dist, offered, with_horse), ([1, 2, 2, 1], ["AI1", "AI4"], ["AI4"]))

    def test_judged_clubs_the_seat_draws_and_otherwise_its_draw_phase_is_skipped(self) -> None:
        expected = {
            "clubs": (["关羽的回合开始。", "无懈响应链结束，当前目标的锦囊效果生效。",
                       "关羽进行兵粮寸断判定，翻开【兵粮寸断】（clubs:4）。", "兵粮寸断判定为梅花，不跳过摸牌阶段。",
                       "关羽摸了2张牌。"], 2),
            "hearts": (["关羽的回合开始。", "无懈响应链结束，当前目标的锦囊效果生效。",
                        "关羽进行兵粮寸断判定，翻开【闪】（hearts:Q）。", "兵粮寸断判定非梅花，关羽跳过该回合摸牌阶段。",
                        "兵粮寸断使关羽跳过本回合摸牌阶段。"], 0),
            "spades": (["关羽的回合开始。", "无懈响应链结束，当前目标的锦囊效果生效。",
                        "关羽进行兵粮寸断判定，翻开【酒】（spades:3）。", "兵粮寸断判定非梅花，关羽跳过该回合摸牌阶段。",
                        "兵粮寸断使关羽跳过本回合摸牌阶段。"], 0),
            "diamonds": (["关羽的回合开始。", "无懈响应链结束，当前目标的锦囊效果生效。",
                          "关羽进行兵粮寸断判定，翻开【闪】（diamonds:3）。", "兵粮寸断判定非梅花，关羽跳过该回合摸牌阶段。",
                          "兵粮寸断使关羽跳过本回合摸牌阶段。"], 0),
        }
        for suit, (lines, drawn) in expected.items():
            with self.subTest(suit=suit):
                engine = scene("five_player_identity")
                card = put_hand(engine, "P1", "bingliang")
                submit(engine, action(engine, kind_id="bingliang", target_id="AI1", card_id=card))
                self.assertEqual(engine.state.cards[card].zone_id, "AI1.judgment")
                draw = engine._zone("draw_pile").card_ids          # the card judged is made the one of the suit
                top = next(c for c in draw if engine._definition(c).suit.value == suit)
                draw.remove(top)
                draw.insert(0, top)
                hand_before = len(engine._zone("AI1.hand").card_ids)
                mark = len(engine.logs)
                run_generator(engine, engine._start_turn(engine._player("AI1")))    # its turn up to the play phase
                self.assertEqual((hand_before, said(engine, mark), engine.state.phase.value,
                                  len(engine._zone("AI1.hand").card_ids), engine.state.cards[card].zone_id),
                                 (0, lines, "play", drawn, "discard_pile"))

    def test_it_is_answered_before_its_judgement_alone(self) -> None:
        engine = scene("five_player_identity")
        card = put_hand(engine, "P1", "bingliang")
        mine = put_hand(engine, "AI2", "negate")
        asked: list[tuple] = []
        engine.ai = RouteAI(lambda _view, request: asked.append((request.player_id, request.message, dict(request.context)))
                            or f"negate:{mine}" if request.kind == "nullification" else None)
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="bingliang", target_id="AI1", card_id=card))
        at_use = (list(asked), said(engine, mark))            # a copy: ``asked`` grows after
        self.assertEqual(at_use, ([], ["孙权使用【兵粮寸断】。"]))
        self.assertEqual(engine.state.cards[card].zone_id, "AI1.judgment")
        mark = len(engine.logs)
        run_generator(engine, engine._resolve_judgment_zone(engine._player("AI1")))
        self.assertEqual((asked, said(engine, mark)), (
            [("AI2", "【兵粮寸断】对关羽的效果。", {"target_id": "AI1", "trick_card_id": card, "trick_kind_id": "bingliang",
                                         "cancelled": False})],
            ["张飞使用【无懈可击】；响应链当前抵消原效果。", "无懈响应链结束，当前目标的锦囊效果被抵消。"],
        ))
        self.assertEqual((engine.state.cards[card].zone_id, engine.state.cards[mine].zone_id),
                         ("discard_pile", "discard_pile"))


# ---- 铁索连环 -----------------------------------------------------------------------------------------------------


class IronChainTests(unittest.TestCase):

    def test_it_chains_a_seat_and_unchains_one_chained_and_names_one_or_two_seats_or_nobody_to_recast(self) -> None:
        engine = scene("five_player_identity")
        chain = put_hand(engine, "P1", "iron_chain")
        named = [a.intent.target_ids for a in engine.available_actions("P1") if a.intent.card_id == chain]
        self.assertEqual((len(named), sorted({len(seats) for seats in named}), "P1" in {s for seats in named for s in seats}),
                         (16, [0, 1, 2], True))               # the recast alone, each of the five seats, and every pair
        self.assertEqual(len([a for a in engine.available_actions("P1") if a.action_id == f"recast:{chain}"]), 1)
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="iron_chain", target_id="AI1", card_id=chain))
        self.assertEqual(chained(engine), ["AI1"])
        again = put_hand(engine, "P1", "iron_chain")
        submit(engine, action(engine, kind_id="iron_chain", target_id="AI1", card_id=again))
        self.assertEqual(chained(engine), [])
        third = put_hand(engine, "P1", "iron_chain")
        submit(engine, next(a.intent for a in engine.available_actions("P1")
                            if a.intent.card_id == third and len(a.intent.target_ids) == 2))
        self.assertEqual(chained(engine), ["AI1", "P1"])
        self.assertEqual(said(engine, mark), [
            "孙权使用【铁索连环】。", "关羽横置武将牌，进入连环状态。", "孙权使用【铁索连环】。",
            "关羽重置武将牌，脱离连环状态。", "孙权使用【铁索连环】。", "孙权横置武将牌，进入连环状态。",
            "关羽横置武将牌，进入连环状态。",
        ])
        self.assertEqual(engine.state.cards[chain].zone_id, "discard_pile")

    def test_attribute_damage_is_carried_to_the_others_of_the_chain_and_unchains_them_all(self) -> None:
        engine = scene("five_player_identity")
        five_chained(engine)
        before = {seat: engine._player(seat).hp for seat in ("P1", "AI1", "AI2", "AI3", "AI4")}
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: blow(engine, "P1", "AI1", 1, "thunder"))
        self.assertEqual(before, {"P1": 5, "AI1": 4, "AI2": 4, "AI3": 4, "AI4": 4})
        self.assertEqual(hp(engine, "P1", "AI1", "AI2", "AI3", "AI4"), (5, 3, 4, 3, 4))
        self.assertEqual(seen, ["AI1:1:thunder:skill", "AI3:1:thunder:skill"])
        self.assertEqual(said(engine, mark), [
            "关羽受到孙权造成的1点雷属性技能伤害，体力降至3。", "连环状态传导此雷伤害至赵云。",
            "赵云受到孙权造成的1点雷属性技能伤害，体力降至3。", "赵云与关羽解除连环状态。",
        ])

    def test_plain_damage_is_not_carried_and_leaves_the_chain(self) -> None:
        engine = scene("five_player_identity")
        five_chained(engine)
        mark = len(engine.logs)
        blow(engine, "P1", "AI1", 1)
        self.assertEqual(hp(engine, "AI1", "AI3"), (3, 4))
        self.assertEqual(chained(engine), ["AI1", "AI3"])
        self.assertEqual(said(engine, mark), ["关羽受到孙权造成的1点技能伤害，体力降至3。"])

    def test_the_chain_carries_on_through_the_death_of_the_seat_struck_first(self) -> None:
        engine = scene("five_player_identity")
        five_chained(engine)
        engine._player("AI1").hp = 1
        engine._player("AI3").hp = 3
        mark = len(engine.logs)
        blow(engine, "P1", "AI1", 2, "fire")
        self.assertEqual((engine._player("AI1").alive, engine._player("AI3").alive, engine.state.result),
                         (False, True, None))
        self.assertEqual(hp(engine, "AI3"), (1,))
        self.assertEqual(said(engine, mark), [
            "关羽受到孙权造成的2点火属性技能伤害，体力降至-1。", "关羽阵亡，身份公开。", "孙权击杀反贼，摸三张牌。",
            "连环状态传导此火伤害至赵云。", "赵云受到孙权造成的2点火属性技能伤害，体力降至1。", "赵云解除连环状态。",
        ])
        self.assertEqual(chained(engine), [])                # the dead leave the chain

    def test_a_chained_seat_that_dies_of_a_carried_blow_carries_no_further(self) -> None:
        """(PENDING 171)  A carried blow carries no further -- and the seat DYING of one is no exception: the dying
        path of the damage asked no ``_transmitted`` (the living path did), so a chained seat that died OF a carried
        blow carried it on again and the seats of the chain took the same blow twice (the seed 20261557's 张飞 and
        周瑜, each hit once since).  赵云 dies of the carried blow: 孙权、曹操 (AI2) and the first struck 关羽 keep
        what they have, the chain is unchained all the same, and the game goes on."""
        engine = scene("five_player_identity")
        five_chained(engine)
        rebel = next(player for player in engine.state.players if player.player_id == "AI3")
        rebel.identity = Identity.REBEL                              # the death is not to end the game
        rebel.identity_public = True
        engine._player("AI3").hp = 1
        mark = len(engine.logs)
        blow(engine, "P1", "AI1", 1, "fire")
        self.assertFalse(engine._player("AI3").alive)                # died OF the carried blow
        self.assertTrue(engine._player("AI1").alive)
        self.assertFalse(engine.finished)
        self.assertEqual(hp(engine, "P1", "AI1", "AI2", "AI4"), (5, 3, 4, 4))   # no second blow on 关羽 or anyone
        self.assertEqual(said(engine, mark), [
            "关羽受到孙权造成的1点火属性技能伤害，体力降至3。", "连环状态传导此火伤害至赵云。",
            "赵云受到孙权造成的1点火属性技能伤害，体力降至0。", "赵云阵亡，身份公开。",
            "孙权击杀反贼，摸三张牌。", "赵云与关羽解除连环状态。",
        ])
        self.assertEqual(chained(engine), [])                # the dead leave the chain, the living are unchained

    def test_a_chained_seat_that_dies_of_a_plain_blow_carries_nothing(self) -> None:
        """A plain blow never carries (the test above), and the seat dying of one is no exception: the death path of
        the damage asked no nature and came apart where the gate's suite drew such a game (2026-12-24).  The others
        keep the chain, the dead one is unchained by its death, and the game goes on."""
        engine = scene("five_player_identity")
        five_chained(engine)
        rebel = next(player for player in engine.state.players if player.player_id == "AI1")
        rebel.identity = Identity.REBEL                              # the death is not to end the game
        rebel.identity_public = True
        engine._player("AI1").hp = 1
        mark = len(engine.logs)
        blow(engine, "P1", "AI1", 1)
        self.assertFalse(engine._player("AI1").alive)
        self.assertFalse(engine.finished)
        self.assertEqual(chained(engine), ["AI3"])
        self.assertEqual(said(engine, mark), ["关羽受到孙权造成的1点技能伤害，体力降至0。", "关羽阵亡，身份公开。",
                          "孙权击杀反贼，摸三张牌。"])

    def test_the_fire_damage_of_a_fire_attack_is_carried(self) -> None:
        engine = scene("five_player_identity")
        five_chained(engine)
        fire = put_hand(engine, "P1", "fire_attack", suit="hearts")
        shown = put_hand(engine, "AI1", "tao", suit="hearts")
        put_hand(engine, "P1", "shan", suit="hearts")          # the card of the suit shown that pays for it
        engine.ai = RouteAI(lambda _view, request: f"show:{shown}" if request.kind == "fire_attack_show" else None)
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire), choose=pays)
        self.assertEqual(hp(engine, "AI1", "AI3"), (3, 3))
        self.assertEqual(said(engine, mark), [
            "孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。",
            "孙权弃置【闪】，关羽受到1点火焰伤害。", "关羽受到孙权造成的1点火属性火攻伤害，体力降至3。",
            "连环状态传导此火伤害至赵云。", "赵云受到孙权造成的1点火属性火攻伤害，体力降至3。", "赵云与关羽解除连环状态。",
        ])

    def test_a_seat_chained_alone_is_unchained_by_attribute_damage_and_kept_by_plain(self) -> None:
        engine = scene("five_player_identity")
        chain = put_hand(engine, "P1", "iron_chain")
        submit(engine, action(engine, kind_id="iron_chain", target_id="AI2", card_id=chain))
        mark = len(engine.logs)
        blow(engine, "P1", "AI2", 1)
        self.assertEqual((chained(engine), said(engine, mark)), (["AI2"], ["张飞受到孙权造成的1点技能伤害，体力降至3。"]))
        mark = len(engine.logs)
        blow(engine, "P1", "AI2", 1, "thunder")
        self.assertEqual((chained(engine), said(engine, mark), hp(engine, "AI2")), (
            [], ["张飞受到孙权造成的1点雷属性技能伤害，体力降至2。", "张飞解除连环状态。"], (2,)))

    def test_a_recast_throws_the_chain_away_for_the_top_card(self) -> None:
        engine = scene()
        chain = put_hand(engine, "P1", "iron_chain")
        top = engine._zone("draw_pile").card_ids[0]
        mark = len(engine.logs)
        submit(engine, next(a.intent for a in engine.available_actions("P1") if a.action_id == f"recast:{chain}"))
        self.assertEqual(list(engine._zone("P1.hand").card_ids), [top])
        self.assertEqual(engine.state.cards[chain].zone_id, "discard_pile")
        self.assertEqual(said(engine, mark), ["孙权重铸【铁索连环】，摸一张牌。"])


# ---- 火杀, 雷杀, 闪电, 朱雀羽扇 ------------------------------------------------------------------------------------


def kill_scene(kind: str, *, armour: str | None = None, weapon: str | None = None, fan: str = "pass") -> dict:
    """The person's one 杀 of the kind at 关羽, who holds nothing and passes (the fan's question answered ``fan``)."""
    engine = scene()
    kill = put_hand(engine, "P1", kind)
    if weapon:
        put_equipment(engine, "P1", weapon)
    if armour:
        put_equipment(engine, "AI1", armour)
    full(engine, "AI1")
    asked: list[str] = []
    mark = len(engine.logs)
    seen = dealt_by(engine, lambda: submit(
        engine, action(engine, kind_id=kind, target_id="AI1", card_id=kill),
        lambda request: asked.append(request.kind) or fan if request.kind == "zhuque_fan" else "pass"))
    return dict(hp=hp(engine, "AI1")[0], seen=seen, asked=asked, lines=said(engine, mark))


LOCKED = "【杀】已锁定关羽为实际目标。"


class NatureOfTheKillTests(unittest.TestCase):
    """The user's word: 雷杀 and 闪电 deal thunder damage, 火杀 and 火攻 fire damage."""

    def test_the_damage_of_each_kill_at_a_plain_seat_and_at_the_vine_armour(self) -> None:
        for name, args, how, wanted in (
            ("plain", ("sha",), {}, (3, ["AI1:1:normal:kill"], [],
                                     ["孙权使用【杀】。", LOCKED, "关羽受到孙权造成的1点杀伤害，体力降至3。"])),
            ("fire", ("sha_fire",), {}, (3, ["AI1:1:fire:kill"], [],
                                         ["孙权使用【火杀】。", LOCKED, "关羽受到孙权造成的1点火属性杀伤害，体力降至3。"])),
            ("thunder", ("sha_thunder",), {}, (3, ["AI1:1:thunder:kill"], [],
                                           ["孙权使用【雷杀】。", LOCKED, "关羽受到孙权造成的1点雷属性杀伤害，体力降至3。"])),
            ("fire at 藤甲", ("sha_fire",), {"armour": "tengjia"},
             (2, ["AI1:1:fire:kill"], [],
              ["孙权使用【火杀】。", LOCKED, "藤甲使关羽受到的火焰伤害+1。", "关羽受到孙权造成的2点火属性杀伤害，体力降至2。"])),
            ("thunder at 藤甲", ("sha_thunder",), {"armour": "tengjia"},
             (3, ["AI1:1:thunder:kill"], [],
              ["孙权使用【雷杀】。", LOCKED, "关羽受到孙权造成的1点雷属性杀伤害，体力降至3。"])),
            ("plain at 藤甲", ("sha",), {"armour": "tengjia"},
             (4, [], [], ["孙权使用【杀】。", LOCKED, "藤甲使普通【杀】对关羽无效。"])),
        ):
            with self.subTest(kill=name):
                facts = kill_scene(*args, **how)
                self.assertEqual((facts["hp"], facts["seen"], facts["asked"], facts["lines"]), wanted)

    def test_the_fan_turns_a_plain_kill_into_a_fire_one_where_its_wearer_says_so_and_is_not_asked_otherwise(self) -> None:
        fan_line = "朱雀羽扇将普通【杀】当火【杀】使用。"
        for name, args, how, wanted in (
            ("plain, yes", ("sha",), {"weapon": "zhuque_fan", "fan": "yes"},
             (3, ["AI1:1:fire:kill"], ["zhuque_fan"], ["孙权使用【杀】。", fan_line, LOCKED, "关羽受到孙权造成的1点火属性杀伤害，体力降至3。"])),
            ("plain, no", ("sha",), {"weapon": "zhuque_fan", "fan": "pass"},
             (3, ["AI1:1:normal:kill"], ["zhuque_fan"], ["孙权使用【杀】。", LOCKED, "关羽受到孙权造成的1点杀伤害，体力降至3。"])),
            ("fire", ("sha_fire",), {"weapon": "zhuque_fan", "fan": "yes"},
             (3, ["AI1:1:fire:kill"], [], ["孙权使用【火杀】。", LOCKED, "关羽受到孙权造成的1点火属性杀伤害，体力降至3。"])),
            ("thunder", ("sha_thunder",), {"weapon": "zhuque_fan", "fan": "yes"},
             (3, ["AI1:1:thunder:kill"], [], ["孙权使用【雷杀】。", LOCKED, "关羽受到孙权造成的1点雷属性杀伤害，体力降至3。"])),
            ("plain at 藤甲, yes", ("sha",), {"weapon": "zhuque_fan", "fan": "yes", "armour": "tengjia"},
             (2, ["AI1:1:fire:kill"], ["zhuque_fan"],
              ["孙权使用【杀】。", fan_line, LOCKED, "藤甲使关羽受到的火焰伤害+1。", "关羽受到孙权造成的2点火属性杀伤害，体力降至2。"])),
        ):
            with self.subTest(kill=name):
                facts = kill_scene(*args, **how)
                self.assertEqual((facts["hp"], facts["seen"], facts["asked"], facts["lines"]), wanted)

    def test_the_qinggang_sword_makes_the_vine_armour_as_if_it_were_not_there(self) -> None:
        for kind, name, word, dealt in (("sha", "杀", "杀", "normal"), ("sha_fire", "火杀", "火属性杀", "fire")):
            with self.subTest(kill=kind):
                facts = kill_scene(kind, weapon="qinggang_sword", armour="tengjia")
                self.assertEqual(facts, dict(hp=3, seen=[f"AI1:1:{dealt}:kill"], asked=[], lines=[
                    f"孙权使用【{name}】。", LOCKED, f"关羽受到孙权造成的1点{word}伤害，体力降至3。"]))

    def test_the_qinggang_sword_reaches_a_kill_alone(self) -> None:
        # in a 杀 it makes every armour as if it were not there (above) -- the lion's cap included
        engine = scene()
        kill = put_hand(engine, "P1", "sha")
        put_hand(engine, "P1", "jiu")
        put_equipment(engine, "P1", "qinggang_sword")
        put_equipment(engine, "AI1", "baiyin_lion")
        full(engine, "AI1")
        submit(engine, action(engine, kind_id="jiu"))
        mark = len(engine.logs)
        submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=kill))
        self.assertEqual((hp(engine, "AI1"), said(engine, mark)), (
            (2,), ["孙权使用【杀】。", "孙权喝过的【酒】发作，此【杀】伤害+1。", LOCKED, "关羽受到孙权造成的2点杀伤害，体力降至2。"]))
        # 南蛮入侵, 万箭齐发 and 火攻 are no 杀: the vine armour stands against them with the sword worn
        for kind, name in (("barbarians", "南蛮入侵"), ("arrows", "万箭齐发")):
            with self.subTest(card=kind):
                other = scene()
                card = put_hand(other, "P1", kind)
                put_equipment(other, "P1", "qinggang_sword")
                put_equipment(other, "AI1", "tengjia")
                full(other, "AI1")
                mark = len(other.logs)
                submit(other, action(other, kind_id=kind, card_id=card))
                self.assertEqual((hp(other, "AI1"), said(other, mark)[:2]),
                                 ((4,), [f"孙权使用【{name}】。", f"藤甲使【{name}】对关羽无效。"]))
        engine, fire, _shown, _spare = fire_scene(armour=True)
        put_equipment(engine, "P1", "qinggang_sword")
        submit(engine, action(engine, kind_id="fire_attack", target_id="AI1", card_id=fire), choose=pays)
        self.assertEqual(hp(engine, "AI1"), (2,))

    def test_lightning_deals_three_thunder_damage(self) -> None:
        engine = scene()
        put_hand(engine, "P1", "lightning")
        submit(engine, action(engine, kind_id="lightning"))
        draw = engine._zone("draw_pile").card_ids
        top = next(c for c in draw if engine._definition(c).suit.value == "spades" and 2 <= engine._definition(c).point <= 9)
        draw.remove(top)
        draw.insert(0, top)
        full(engine, "P1")
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: run_generator(engine, engine._resolve_judgment_zone(engine._player("P1"))))
        self.assertEqual((hp(engine, "P1"), seen, engine._definition(top).name), ((1,), ["P1:3:thunder:lightning"], "杀"))
        self.assertEqual(said(engine, mark), [
            "无懈响应链结束，当前目标的锦囊效果生效。", "孙权进行闪电判定，翻开【杀】（spades:8）。",
            "闪电判定为黑桃2至9，造成3点无来源伤害。", "孙权受到无来源造成的3点雷属性闪电伤害，体力降至1。",
        ])


# ---- 藤甲, 白银狮子, 古锭刀, 骅骝 ----------------------------------------------------------------------------------


class TheEquipmentTests(unittest.TestCase):

    def test_the_vine_armour_voids_a_plain_kill_the_barbarians_and_the_arrows(self) -> None:
        for kind, answer, wanted in (
            ("sha", "flash", (4, 4, [], 2, ["孙权使用【杀】。", LOCKED, "藤甲使普通【杀】对关羽无效。"])),
            ("barbarians", "kill", (4, 3, [], 2, ["孙权使用【南蛮入侵】。", "藤甲使【南蛮入侵】对关羽无效。",
                                                  "无懈响应链结束，当前目标的锦囊效果生效。",
                                                  "张飞受到孙权造成的1点南蛮入侵伤害，体力降至3。"])),
            ("arrows", "flash", (4, 3, [], 2, ["孙权使用【万箭齐发】。", "藤甲使【万箭齐发】对关羽无效。",
                                               "无懈响应链结束，当前目标的锦囊效果生效。",
                                               "张飞受到孙权造成的1点万箭齐发伤害，体力降至3。"])),
        ):
            with self.subTest(card=kind):
                engine = scene()
                card = put_hand(engine, "P1", kind)
                put_equipment(engine, "AI1", "tengjia")
                put_hand(engine, "AI1", "shan")              # 关羽 could answer, and is not asked
                put_hand(engine, "AI1", "sha")
                full(engine, "AI1", "AI2")
                asked: list[tuple] = []
                engine.ai = RouteAI(lambda _view, request: asked.append((request.player_id, request.kind))
                                    or choose(request, answer) if request.kind in ("flash", "barbarians", "arrows") else None)
                mark = len(engine.logs)
                submit(engine, action(engine, kind_id=kind, target_id="AI1" if kind == "sha" else None, card_id=card))
                self.assertEqual((hp(engine, "AI1")[0], hp(engine, "AI2")[0], asked,
                                  len(engine._zone("AI1.hand").card_ids), said(engine, mark)), wanted)

    def test_the_silver_lion_caps_a_blow_at_one_and_heals_its_bearer_when_it_is_lost(self) -> None:
        engine = scene()
        lion = put_equipment(engine, "AI1", "baiyin_lion")
        full(engine, "AI1")
        mark = len(engine.logs)
        seen = dealt_by(engine, lambda: blow(engine, "P1", "AI1", 3))
        self.assertEqual((hp(engine, "AI1"), seen, said(engine, mark)), (
            (3,), ["AI1:3:normal:skill"], ["白银狮子防止了2点多余的伤害。", "关羽受到孙权造成的1点技能伤害，体力降至3。"]))
        blow(engine, "P1", "AI1", 1)
        self.assertEqual(hp(engine, "AI1"), (2,))
        run_generator(engine, engine._discard_with_loss_triggers(lion))
        self.assertEqual((hp(engine, "AI1"), said(engine, mark)[-2:], engine.state.cards[lion].zone_id), (
            (3,), ["关羽失去白银狮子，回复1点体力。", "关羽回复1点体力，当前3/4。"], "discard_pile"))
        # lost at its most: nothing is regained, and the line before the heal's says so
        fresh = scene()
        again = put_equipment(fresh, "AI1", "baiyin_lion")
        full(fresh, "AI1")
        mark = len(fresh.logs)
        run_generator(fresh, fresh._discard_with_loss_triggers(again))
        self.assertEqual((hp(fresh, "AI1"), said(fresh, mark), fresh.state.cards[again].zone_id), (
            (4,), ["关羽失去白银狮子，体力已满。", "关羽回复0点体力，当前4/4。"], "discard_pile"))

    def test_the_guzhu_dao_adds_one_where_the_target_holds_nothing(self) -> None:
        for hand, wanted in ((0, (2, ["古锭刀：关羽没有手牌，伤害+1。", "关羽受到孙权造成的2点杀伤害，体力降至2。"])),
                             (1, (3, [LOCKED, "关羽受到孙权造成的1点杀伤害，体力降至3。"]))):
            with self.subTest(hand=hand):
                engine = scene()
                kill = put_hand(engine, "P1", "sha")
                put_equipment(engine, "P1", "guzhu_dao")
                full(engine, "AI1")
                for _ in range(hand):
                    put_hand(engine, "AI1", "tao")
                mark = len(engine.logs)
                submit(engine, action(engine, kind_id="sha", target_id="AI1", card_id=kill))
                self.assertEqual((hp(engine, "AI1")[0], said(engine, mark)[-2:], engine.kill_targets("P1")),
                                 (*wanted, ("AI1", "AI2")))

    def test_the_hualiu_is_a_plus_one_horse(self) -> None:
        engine = scene("five_player_identity")
        seats = ("P1", "AI2", "AI3", "AI4")
        before = [engine.distance(seat, "AI1") for seat in seats]
        put_equipment(engine, "AI1", "hualiu")
        self.assertEqual((before, [engine.distance(seat, "AI1") for seat in seats], engine.distance("AI1", "P1"),
                          engine.kill_targets("AI1")), ([1, 1, 2, 2], [2, 2, 3, 3], 1, ("P1", "AI2")))


# ---- 王牌 ---------------------------------------------------------------------------------------------------------


class TheAceOfTheDeemedKillsTests(unittest.TestCase):
    """A 杀 the 王牌 of 太阳精灵 lends its kind deals the damage of that kind."""

    def test_a_deemed_fire_or_thunder_kill_deals_fire_or_thunder_damage(self) -> None:
        for kind, wanted in (
            ("sha_fire", (2, ["AI1:1:fire:kill"], ["关羽受到太阳精灵造成的2点火属性杀伤害，体力降至2。"])),
            ("sha_thunder", (3, ["AI1:1:thunder:kill"], ["关羽受到太阳精灵造成的1点雷属性杀伤害，体力降至3。"])),
            ("sha", (4, [], [])),
        ):
            with self.subTest(kill=kind):
                game = sc.scene(("espeon", "guanyu"), seed=20261230)
                sc.clear_hand(game, "P1", "AI1")
                tao = sc.give(game, "P1", "tao")[0]
                sc.equip(game, "AI1", "tengjia")
                full(game, "AI1")
                seen = dealt_by(game, lambda: sc.play(game, f"skill:wangpai:{kind}:{tao}:AI1", Router()))
                self.assertEqual((hp(game, "AI1")[0], seen, [text for text in sc.texts(game) if "伤害" in text][-1:]), wanted)

    def test_the_lone_card_is_lent_to_answer_with_except_where_it_is_the_answer_already(self) -> None:
        """``{what is asked: whether 王牌 lends the lone card for it}``.  A 火杀 and a 雷杀 answer a call for a 杀 by
        themselves: until the evening of 2026-12-23 the skill lent them for it a second time, and the seat was offered
        the same card twice."""
        lent_as = {"sha": True, "shan": True, "tao": True, "negate": False}
        for kind, wanted in (("sha", {**lent_as, "sha": False}),
                             ("sha_fire", {**lent_as, "sha": False}),
                             ("sha_thunder", {**lent_as, "sha": False}),
                             ("jiu", lent_as),
                             ("tao", {**lent_as, "tao": False}),
                             ("shan", {**lent_as, "shan": False})):
            with self.subTest(card=kind):
                game = sc.scene(("espeon", "guanyu"))
                sc.clear_hand(game, "P1")
                sc.give(game, "P1", kind)
                self.assertEqual({asked: bool(game.response_options("P1", asked)) for asked in lent_as}, wanted)


# ---- the computer -------------------------------------------------------------------------------------------------


OPEN = ("lord", "loyalist", "rebel", "rebel", "turncoat")
"""The public table of these scenes: the person the lord, AI1 his loyalist, AI2 and AI3 rebels, AI4 the turncoat -- the
seat beside the lord (AI2 and AI3 are two seats away)."""
NEAR_REBEL = ("lord", "loyalist", "rebel", "turncoat", "rebel")
"""The same table with the turncoat two seats away and a rebel beside the lord.  Since #82 (2026-12-29) the lord's side
strikes rebels alone while a rebel lives and leaves the turncoat be: on ``OPEN`` the lord has nobody beside him he may
strike, so the scenes that need a 杀 worth playing stand on this table and one stands on ``OPEN`` for the rule."""


def seat_of(view, player_id: str):
    return next(player for player in view.players if player.player_id == player_id)


class TheComputerTests(unittest.TestCase):
    """What the computer makes of the new cards (``engine/ai_cards.py``): pinned as what the probe printed -- that
    each rule moves the value the way it says, never that the numbers are the best there are (the arena's to say)."""

    def test_a_plain_kill_is_never_spent_at_the_vine_armour_and_a_fire_one_is_worth_more_there(self) -> None:
        engine = five("sunquan", OPEN, public=True)
        put_equipment(engine, "AI2", "tengjia")
        view = engine.observation_for("P1")
        own, rebel = seat_of(view, "P1"), seat_of(view, "AI2")
        beliefs = simple_beliefs(view)
        self.assertEqual((ai_cards._public_equipment(rebel), rebel.hp, ai_cards._harm_score(view, own, rebel, beliefs, 60, damage=True)),
                         ({"tengjia"}, 4, 72))
        self.assertEqual({nature: kill_value(view, own, rebel, beliefs, "red", nature) for nature in ("normal", "fire", "thunder")},
                         {"normal": NEVER, "fire": 92, "thunder": 72})
        bare = set_players(view, AI2={"equipment_card_ids": ()})
        self.assertEqual({nature: kill_value(bare, own, seat_of(bare, "AI2"), simple_beliefs(bare), "red", nature)
                          for nature in ("normal", "fire", "thunder")}, {"normal": 72, "fire": 72, "thunder": 72})
        sword = set_players(view, P1={"equipment_card_ids": (card_of("qinggang_sword"),)})
        self.assertEqual({nature: kill_value(sword, seat_of(sword, "P1"), rebel, beliefs, "red", nature)
                          for nature in ("normal", "fire", "thunder")}, {"normal": 72, "fire": 72, "thunder": 72})
        low = set_players(view, AI2={"hp": 1})
        self.assertEqual({nature: kill_value(low, own, seat_of(low, "AI2"), simple_beliefs(low), "red", nature)
                          for nature in ("fire", "thunder")}, {"fire": 142, "thunder": 122})

    def held(self, *hand: str, armour_at=(), public: bool = True, roles: tuple[str, ...] = NEAR_REBEL):
        """``(the cards dealt into the hand, what each action is worth, what each computer takes, what the drink is
        worth where the seat's actions are not given)``: the person is the lord and holds ``hand``, on the table
        ``roles`` (a rebel beside him unless the scene says ``OPEN``)."""
        engine = five("sunquan", roles, public=public)
        for seat in armour_at:
            put_equipment(engine, seat, "tengjia")
        cards = [put_hand(engine, "P1", kind) for kind in hand]
        view = engine.observation_for("P1")
        actions = tuple(a for a in engine.available_actions("P1") if a.intent.card_id)
        short = lambda action_id: action_id.replace("card:", "")  # noqa: E731
        worth = {short(a.action_id): card_score(view, a, simple_beliefs(view), actions) for a in actions}
        taken = {name: short(result[0]) if result[0] else None
                 for name, result in ((name, chosen(policy, view, actions)) for name, policy in all_policies("sunquan").items())}
        bare = {short(a.action_id): card_score(view, a) for a in actions if "jiu" in a.action_id}
        return cards, worth, taken, bare

    @staticmethod
    def named(action_id: str, cards: list[str], hand: tuple[str, ...]) -> str:
        """``jiu``, or ``<the kind of the card>@<the seat it names>``, for an action id as the engine writes it
        (``play:kill:<card>:AI4`` for a 杀 of any nature)."""
        kind_by_card = dict(zip((card.removeprefix("card:") for card in cards), hand))
        head, card_id, *targets = action_id.split(":")[1:]
        return "jiu" if head == "jiu" else kind_by_card[card_id] + ("@" + targets[0] if targets else "")

    def test_the_drink_is_taken_only_where_a_kill_of_the_hand_would_be_played(self) -> None:
        nobody = {"baseline": None, "simple": None, "medium": None, "hard": None}
        fire_first = {"baseline": "sha_fire@AI4", "simple": "sha_fire@AI4", "medium": "sha_fire@AI4", "hard": "sha_fire@AI4"}
        for hand, armour_at, public, worth_wanted, taken_wanted, roles in (
            # a drink with no 杀 behind it, one whose 杀 no seat is worth (their identities hidden, or every reachable
            # seat in a 藤甲 that voids a plain 杀): worth nothing, and no computer takes it
            (("jiu",), (), True, {"jiu": DECLINED}, nobody, NEAR_REBEL),
            (("jiu", "sha"), (), False, {"jiu": DECLINED, "sha@AI1": DECLINED, "sha@AI4": DECLINED}, nobody, NEAR_REBEL),
            (("jiu", "sha"), ("AI1", "AI4"), True, {"jiu": DECLINED, "sha@AI1": NEVER, "sha@AI4": NEVER}, nobody, NEAR_REBEL),
            (("jiu", "sha_fire"), ("AI4",), False, {"jiu": DECLINED, "sha_fire@AI1": DECLINED, "sha_fire@AI4": DECLINED}, nobody,
             NEAR_REBEL),
            # on OPEN the turncoat is the seat beside the lord and both rebels out of reach: the lord's side leaves him be
            # while a rebel lives (#82), so the 杀 at him is worth nothing and neither is the drink -- until 2026-12-29 the
            # lord drank and struck the turncoat (60, the fire one at a 藤甲 80)
            (("jiu", "sha"), (), True, {"jiu": DECLINED, "sha@AI1": DECLINED, "sha@AI4": DECLINED}, nobody, OPEN),
            (("sha", "sha_fire"), ("AI4",), True,
             {"sha@AI1": DECLINED, "sha@AI4": NEVER, "sha_fire@AI1": DECLINED, "sha_fire@AI4": DECLINED}, nobody, OPEN),
            # where a 杀 of the hand is worth playing, the drink is worth 40; the fire one is what is played at a 藤甲
            (("jiu", "sha"), (), True, {"jiu": 40, "sha@AI1": DECLINED, "sha@AI4": 72},
             {"baseline": "sha@AI4", "simple": "sha@AI4", "medium": "jiu", "hard": "jiu"}, NEAR_REBEL),
            (("jiu", "sha_fire"), ("AI4",), True, {"jiu": 40, "sha_fire@AI1": DECLINED, "sha_fire@AI4": 92}, fire_first, NEAR_REBEL),
            (("jiu", "sha_fire"), ("AI1", "AI4"), True, {"jiu": 40, "sha_fire@AI1": DECLINED, "sha_fire@AI4": 92}, fire_first,
             NEAR_REBEL),
            (("sha", "sha_fire"), ("AI4",), True,
             {"sha@AI1": DECLINED, "sha@AI4": NEVER, "sha_fire@AI1": DECLINED, "sha_fire@AI4": 92}, fire_first, NEAR_REBEL),
        ):
            with self.subTest(hand=hand, armour=armour_at, public=public, roles=roles):
                cards, worth, taken, bare = self.held(*hand, armour_at=armour_at, public=public, roles=roles)
                self.assertEqual({self.named(a, cards, hand): value for a, value in worth.items()}, worth_wanted)
                self.assertEqual({who: self.named(a, cards, hand) if a else None for who, a in taken.items()}, taken_wanted)
                # where the seat's actions are not given, any 杀 of the hand does (a caller that has only the view)
                drink = [card for card, kind in zip(cards, hand) if kind == "jiu"]
                self.assertEqual(bare, {f"play:jiu:{card.removeprefix('card:')}": DECLINED if len(hand) == 1 else 40
                                  for card in drink})

    def test_where_the_actions_are_not_given_any_kill_of_the_hand_strengthens_the_drink(self) -> None:
        engine = five("sunquan", OPEN, public=True)
        jiu = put_hand(engine, "P1", "jiu")
        view = engine.observation_for("P1")
        self.assertEqual(card_score(view, play("jiu", jiu)), DECLINED)
        put_hand(engine, "P1", "sha")
        view = engine.observation_for("P1")
        self.assertEqual((card_score(view, play("jiu", jiu)), DECLINED, NEVER), (40, -10, -1000))


# -- a 杀 is a 杀: the framework's own words and the computer's own rules (2026-12-23, after master was merged) ------


def whom_it_asks(engine: GameEngine, card_id: str):
    """What ``ask_card_targets`` comes to for the card: the question it asks (its kind, what it offers, and how many it
    takes -- the least and the most), or what it returns without asking one."""
    question = engine.ask_card_targets("P1", "use", "预知", "将牌用于…", card_id)
    try:
        first = next(question)
    except StopIteration as stop:
        return ("returns", stop.value)
    return ("asks", first.kind, [(option.choice_id, option.category) for option in first.options],
            (first.min_choices, first.max_choices))


class AKillIsAKillTests(unittest.TestCase):
    """The skills that use a card of the hand AS IT IS (预知's, 不眠's and 动指's "use it at once") and the computer's
    own rules know the cards of the 军争篇 for what they are: a 火杀 and a 雷杀 are a 杀; 酒, 兵粮寸断, 火攻 and 铁索连环
    are cards a play phase uses; a blow struck with any of them is a blow.  Until the evening of 2026-12-23 the
    framework asked nobody whom a 火杀 was used at (预知 handed one to a seat and it was used naming nobody), called
    火攻, 酒 and 兵粮寸断 unusable, let 兵粮寸断 reach as far as it liked through a skill, and the computer read no
    blow at all in a 火杀, a 雷杀, a 火攻 or a 兵粮寸断, kept its 火杀 out of 青龙偃月刀's second blow and would not
    take 裸衣 on one."""

    def test_the_framework_says_of_each_new_card_whether_it_may_be_used_now_and_whom_it_asks_it_of(self) -> None:
        one_seat = ("asks", "use", [("target:AI1", "target")], (1, 1))
        for kind, wanted in (
            ("sha", (True, ("AI1",), one_seat)),
            ("sha_fire", (True, ("AI1",), one_seat)),          # a fire kill is a 杀
            ("sha_thunder", (True, ("AI1",), one_seat)),
            ("jiu", (True, (), ("returns", ()))),
            ("bingliang", (True, ("AI1",), one_seat)),
            ("fire_attack", (False, (), ("returns", None))),   # nobody holds a card to show: no one to name
            ("iron_chain", (True, ("P1", "AI1"),
                            ("asks", "use", [("target:P1", "target"), ("target:AI1", "target")], (1, 2)))),   # one seat, or two
            ("shan", (False, (), ("returns", ()))),            # what only answers is never usable now
            ("negate", (False, (), ("returns", ()))),
        ):
            with self.subTest(kind=kind):
                game = sc.scene(("xatu", "caocao"))
                sc.clear_hand(game)
                card = sc.give(game, "P1", kind)[0]
                self.assertEqual((game.usable_now("P1", card), game.card_targets("P1", kind, card), whom_it_asks(game, card)),
                                 wanted)
        game = sc.scene(("xatu", "caocao"))
        sc.clear_hand(game)
        card = sc.give(game, "P1", "fire_attack")[0]
        sc.give(game, "AI1", "shan")
        self.assertEqual((game.usable_now("P1", card), game.card_targets("P1", "fire_attack", card), whom_it_asks(game, card)),
                         (True, ("AI1",), one_seat))

    def test_qicai_lifts_the_supply_cut_s_distance_as_it_lifts_the_steal_s(self) -> None:
        for hero, named in (("sunquan", ("AI1", "AI4")),                            # a seat within the distance of one
                            ("huangyueying", ("AI1", "AI2", "AI3", "AI4"))):        # 奇才: a trick has no distance
            with self.subTest(hero=hero):
                engine = scene("five_player_identity", hero=hero)
                card = put_hand(engine, "P1", "bingliang")
                offered = tuple(sorted(seat for a in engine.available_actions("P1") if a.intent.card_id == card
                                       for seat in a.intent.target_ids))
                self.assertEqual((offered, engine.card_targets("P1", "bingliang", card)), (named, named))

    def test_a_fire_or_thunder_kill_used_at_once_is_used_at_the_seat_it_names(self) -> None:
        for kind, dealt in (("sha", "1点杀伤害"), ("sha_fire", "1点火属性杀伤害"), ("sha_thunder", "1点雷属性杀伤害")):
            with self.subTest(kill=kind):
                # 预知 hands the card to a seat, which uses it at once: whom, is asked
                game = sc.scene(("xatu", "caocao"))
                sc.clear_hand(game)
                sc.give(game, "P1", "tao")
                card, _duel = sc.top(game, kind, "duel")
                route = Router({"yuzhi:say": "basic", "yuzhi:to": "target:AI1", "ask:yuzhi": sc.YES, "yuzhi:rest": "top"})
                self.assertTrue(sc.play(game, "skill:yuzhi", route))
                self.assertEqual(sc.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"), ("AI1", "ask:yuzhi"),
                                                   ("AI1", "ask:yuzhi:use"), ("P1", "yuzhi:rest")])
                self.assertEqual((hp(game, "P1")[0], sc.zone(game, card)), (3, "discard_pile"))
                self.assertIn(f"预言鸟受到曹操造成的{dealt}，体力降至3。", sc.texts(game))
                # 动指 reveals it on the draw pile and uses it
                game = sc.scene(("mew", "caocao"))
                sc.clear_hand(game)
                sc.give(game, "P1", "draw_two")
                card, _tao = sc.top(game, kind, "tao")
                sc.top(game, "shan", "dilu")                 # above them: what 无中生有 draws
                route = Router({"dongzhi": sc.YES, "dongzhi:give": "target:P1", "dongzhi:target": "target:AI1"})
                self.assertTrue(sc.play(game, "play:draw_two", route))
                self.assertEqual(sc.asked(route), [("P1", "dongzhi"), ("P1", "dongzhi:target"), ("AI1", "jianxiong")])
                self.assertEqual((hp(game, "AI1")[0], sc.zone(game, card)), (3, "discard_pile"))
                self.assertIn(f"曹操受到梦幻造成的{dealt}，体力降至3。", sc.texts(game))

    def test_bumian_counts_a_fire_or_thunder_kill_among_the_hand_s_usable_cards(self) -> None:
        for kind, asked in (("sha", []), ("sha_fire", []), ("sha_thunder", []),
                            ("shan", [("P1", "bumian")])):          # nothing usable: it may offer to use what it gained
            with self.subTest(kind=kind):
                game = sc.scene(("hoothoot", "caocao"))
                sc.clear_hand(game)
                sc.give(game, "P1", kind)
                sc.top(game, "tao", "shan")
                route = Router({"bumian": sc.YES, "bumian:use": "target:AI1"})
                self.assertTrue(sc.play(game, "skill:bumian", route))
                self.assertEqual(sc.asked(route), asked)

    def test_the_computer_reads_a_blow_of_the_new_cards_as_a_blow_and_answers_with_the_new_kills(self) -> None:
        lord = five().observation_for("P1")
        at_the_lord = {"loyalist": 0.003, "rebel": 0.915, "turncoat": 0.082}
        for kind in ("sha", "sha_fire", "sha_thunder", "fire_attack", "bingliang"):
            with self.subTest(kind=kind):
                struck = identities.seen(lord, "AI3", kind, "P1")
                after = identities.infer_public_identities(struck)
                self.assertEqual((identities.rounded(after["AI3"]), simple_beliefs(struck)["AI3"]), (at_the_lord, after["AI3"]))
        for kind in ("iron_chain", "jiu"):                   # they hurt nobody by themselves
            with self.subTest(kind=kind):
                self.assertEqual(identities.infer_public_identities(identities.seen(lord, "AI3", kind, "P1"))["AI3"],
                                 identities.PRIOR)
        spear = ChoiceOption("continue:serpent_spear", "丈八蛇矛：两张手牌当【杀】", "continue")
        for kinds in (("sha", "shan"), ("sha_fire", "shan"), ("sha_thunder", "shan"), ("sha_fire", "sha_thunder")):
            with self.subTest(hand=kinds):
                engine, cards = seated("caocao", [(kind, None) for kind in kinds])
                request = answers.asked("qinglong_followup", answers.option("stop", "pass"),
                                        *(answers.option(f"continue:{card}", "continue", card) for card in cards), spear)
                self.assertEqual(answers.answer(answers.struck(engine.observation_for("P1"), "AI1"), request),
                                 (f"continue:{cards[0]}", "the_kill_worth_the_least_kept"))    # not the spear's two cards
        request = answers.asked("luoyi", answers.option("yes", "yes"), answers.option("pass", "pass"))
        for kinds, taken in ((("sha", "shan"), "yes"), (("sha_fire", "shan"), "yes"), (("sha_thunder", "shan"), "yes"),
                             (("fire_attack", "shan"), "pass")):          # 裸衣 makes no 火攻 stronger
            with self.subTest(hand=kinds):
                engine, _cards = seated("xuchu", [(kind, None) for kind in kinds])
                self.assertEqual(answers.answer(engine.observation_for("P1"), request),
                                 (taken, "a_kill_or_a_duel_in_the_hand_to_make_stronger" if taken == "yes"
                                  else "nothing_in_the_hand_to_make_stronger"))


# -- 铁索连环 used at once: one seat or two (2026-12-24, the user's word) --------------------------------------------------


THEIRS = ("caocao", "sunquan", "guanyu", "zhenji")
"""The other seats of the scenes here, in the order of their ids: 曹操 (AI1), 孙权 (AI2), 关羽 (AI3) and 甄姬 (AI4)."""

SEATS_OFFERED = ["target:P1", "target:AI1", "target:AI2", "target:AI4", "target:AI3"]
"""The seats each question here offers, in the order the framework lists them (``kit.seats``): the seats alone -- no
way to recast the card."""


def chain_on_the_pile(hero: str, *hand: str) -> tuple[GameEngine, str]:
    """The play phase of the person's (``hero``, at P1) in five players with ``THEIRS`` at the other seats, every hand
    empty but the person's ``hand``, and a 【铁索连环】 on the draw pile over a 【桃】.  The card, and its id."""
    game = sc.scene((hero,) + THEIRS)
    sc.clear_hand(game)
    sc.give(game, "P1", *hand)
    card, _tao = sc.top(game, "iron_chain", "tao")
    return game, card


def seats_of(route: Router, kind: str):
    """Of the question ``kind`` the route was asked: how many it takes (the least and the most) and the ids it offers."""
    request = next(item for item in route.asked if item.kind == kind)
    return (request.min_choices, request.max_choices), [option.choice_id for option in request.options]


class TheChainUsedAtOnceTests(unittest.TestCase):
    """Where a skill has a 铁索连环 used AT ONCE -- 预知 hands it to a seat, 动指 reveals it on the draw pile, 不眠 gains
    it -- the seat that uses it names ONE character or TWO, as the play phase lets it (the user's word of 2026-12-24:
    「立即使用」里的铁索连环…使用应该是选择一名/两名角色; until that morning the framework asked for one seat alone
    and the second named with it was refused).  重铸 is not using the card: none of the three offers it.  The computer,
    asked the same question, names one -- the enemy lowest in its eyes."""

    def test_the_chain_alone_takes_two_seats_where_a_skill_has_a_card_used_at_once(self) -> None:
        # 治愈铃声 names one seat too (2027-01-03: it was an aura and is a trick of the pack since)
        self.assertEqual(tuple(seats_at_most(kind) for kind in AIMED_TRICKS), (1, 1, 1, 1, 1, 1, 2, 1))
        self.assertEqual(tuple(seats_at_most(kind) for kind in ("sha", "sha_fire", "sha_thunder", "tao", "draw_two")), (1,) * 5)

    def test_through_yuzhi_the_seat_that_uses_it_names_one_seat_or_two_and_never_three(self) -> None:
        giving_to_itself = {"yuzhi:say": "trick", "yuzhi:to": "target:P1", "ask:yuzhi": sc.YES, "yuzhi:rest": "top"}
        handed, used, back = ("预言鸟发动预知，将【铁索连环】（spades:J）交给预言鸟。", "预言鸟使用【铁索连环】。",
                              "预言鸟发动预知，将【桃】（hearts:4）置于牌堆顶。")
        for named, chained_seats, turned in ((("target:AI1", "target:AI3"), ["AI1", "AI3"],       # two
                                              ["曹操横置武将牌，进入连环状态。", "关羽横置武将牌，进入连环状态。"]),
                                             ("target:AI2", ["AI2"], ["孙权横置武将牌，进入连环状态。"])):   # one, as a page sends one
            with self.subTest(named=named):
                game, card = chain_on_the_pile("xatu", "tao")
                route = Router(dict(giving_to_itself, **{"yuzhi:use": named}))
                self.assertTrue(sc.play(game, "skill:yuzhi", route))
                self.assertEqual(sc.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"), ("P1", "ask:yuzhi"),
                                                   ("P1", "yuzhi:use"), ("P1", "yuzhi:rest")])
                self.assertEqual(seats_of(route, "yuzhi:use"), ((1, 2), SEATS_OFFERED))
                self.assertEqual((chained(game), sc.zone(game, card)), (chained_seats, "discard_pile"))
                self.assertEqual(sc.texts(game)[-(3 + len(turned)):], [handed, used, *turned, back])
        # handed to another seat, which uses it at once on itself and its neighbour
        game, card = chain_on_the_pile("xatu", "tao")
        route = Router({"yuzhi:say": "trick", "yuzhi:to": "target:AI1", "AI1:ask:yuzhi": sc.YES,
                        "AI1:ask:yuzhi:use": ("target:AI1", "target:AI2"), "yuzhi:rest": "top"})
        self.assertTrue(sc.play(game, "skill:yuzhi", route))
        self.assertEqual(sc.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"), ("AI1", "ask:yuzhi"),
                                           ("AI1", "ask:yuzhi:use"), ("P1", "yuzhi:rest")])
        self.assertEqual(seats_of(route, "ask:yuzhi:use"), ((1, 2), SEATS_OFFERED))
        self.assertEqual((chained(game), sc.zone(game, card)), (["AI1", "AI2"], "discard_pile"))
        self.assertEqual(sc.texts(game)[-5:], [
            "预言鸟发动预知，将【铁索连环】（spades:J）交给曹操。", "曹操使用【铁索连环】。",
            "曹操横置武将牌，进入连环状态。", "孙权横置武将牌，进入连环状态。", back])
        # three: not an answer -- refused before anything moves
        game, card = chain_on_the_pile("xatu", "tao")
        route = Router(dict(giving_to_itself, **{"yuzhi:use": ("target:AI1", "target:AI2", "target:AI3")}))
        with self.assertRaisesRegex(ValueError, "incorrect number of choices"):
            sc.play(game, "skill:yuzhi", route)
        self.assertEqual((chained(game), sc.zone(game, card)), ([], "P1.hand"))

    def test_through_dongzhi_the_chain_revealed_is_used_at_one_seat_or_two(self) -> None:
        said = ["亮出牌堆顶1张牌：【铁索连环】（spades:J）。", "梦幻发动动指，动指：记录铁索连环的类别并使用之。",
                "梦幻发动动指，使用【铁索连环】。"]
        for named, chained_seats, turned in ((("target:AI1", "target:AI2"), ["AI1", "AI2"],
                                              ["曹操横置武将牌，进入连环状态。", "孙权横置武将牌，进入连环状态。"]),
                                             ("target:AI4", ["AI4"], ["甄姬横置武将牌，进入连环状态。"])):
            with self.subTest(named=named):
                game, card = chain_on_the_pile("mew", "draw_two")
                sc.top(game, "shan", "dilu")                # above them: what 无中生有 draws
                route = Router({"dongzhi": sc.YES, "dongzhi:target": named})
                self.assertTrue(sc.play(game, "play:draw_two", route))
                self.assertEqual(sc.asked(route), [("P1", "dongzhi"), ("P1", "dongzhi:target"), ("P1", "dongzhi:give")])
                self.assertEqual(seats_of(route, "dongzhi:target"), ((1, 2), SEATS_OFFERED))
                self.assertEqual((chained(game), sc.zone(game, card)), (chained_seats, "discard_pile"))
                self.assertEqual(sc.texts(game)[-(5 + len(turned)):-2], [*said, *turned])

    def test_through_bumian_the_person_s_one_question_lets_one_seat_or_two_and_never_three(self) -> None:
        gained, used = "猫头夜鹰发动不眠，获得【铁索连环】（spades:J），其余0张置入弃牌堆。", "猫头夜鹰发动不眠，使用【铁索连环】。"
        for named, chained_seats, turned in ((("target:P1", "target:AI2"), ["AI2", "P1"],       # ``chained`` sorts
                                              ["猫头夜鹰横置武将牌，进入连环状态。", "孙权横置武将牌，进入连环状态。"]),
                                             ("target:AI3", ["AI3"], ["关羽横置武将牌，进入连环状态。"])):
            with self.subTest(named=named):
                game, card = chain_on_the_pile("hoothoot", "shan")
                game.segments = True                     # as the table lays the engine: the 段 is asked whole
                route = Router({"bumian:use": named})
                self.assertTrue(sc.play(game, "skill:bumian", route))
                self.assertEqual(sc.asked(route), [("P1", "bumian:use")])
                request = route.asked[0]
                # the whole 段: 取消 first, then the seats; the place itself takes one or two
                self.assertEqual(((request.min_choices, request.max_choices), [option.choice_id for option in request.options]),
                                 ((0, 2), ["pass", *SEATS_OFFERED]))
                self.assertEqual([(place["kind"], place["least"], place["most"]) for place in dict(request.context)["segment"]],
                                 [("bumian:use", 1, 2)])
                self.assertEqual((chained(game), sc.zone(game, card)), (chained_seats, "discard_pile"))
                self.assertEqual(sc.texts(game)[-(2 + len(turned)):], [gained, used, *turned])
        game, card = chain_on_the_pile("hoothoot", "shan")
        game.segments = True
        route = Router({"bumian:use": ("target:AI1", "target:AI2", "target:AI3")})
        with self.assertRaisesRegex(ValueError, "incorrect number of choices"):
            sc.play(game, "skill:bumian", route)
        self.assertEqual((chained(game), sc.zone(game, card)), ([], "P1.hand"))       # refused before anything moved

    def test_the_computer_names_one_seat_where_it_uses_the_chain_at_once(self) -> None:
        # the plain question, by its hint
        game = sc.scene(("xatu", "caocao"))
        sc.clear_hand(game)
        card = sc.give(game, "P1", "iron_chain")[0]
        question = game.ask_card_targets("P1", "use", "预知", "将牌用于…", card)
        request = next(question)
        self.assertEqual(ai._by_hint(game.observation_for("P1"), request, dict(request.context)["ai"]), ("target:AI1",))
        # 预知 hands it to 曹操, a computer's seat: whether, and whom, are the computer's
        game, card = chain_on_the_pile("xatu", "tao")
        caocao = ai.make_ai_policies(game.state.players, seed=20261211, difficulty=Difficulty("medium"))["AI1"]
        route = Router({"yuzhi:say": "trick", "yuzhi:to": "target:AI1",
                        "AI1:ask:yuzhi": lambda request: caocao.choose_option(game.observation_for("AI1"), request),
                        "AI1:ask:yuzhi:use": lambda request: caocao.choose_option(game.observation_for("AI1"), request),
                        "yuzhi:rest": "top"})
        self.assertTrue(sc.play(game, "skill:yuzhi", route))
        self.assertEqual(sc.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"), ("AI1", "ask:yuzhi"),
                                           ("AI1", "ask:yuzhi:use"), ("P1", "yuzhi:rest")])
        # the pool of ``all`` grew the pack L00 and the scene's drawn identities moved with it (2026-12-24): 曹操 reads
        # 孙权 as of its side no more, and chains him, not 甄姬
        self.assertEqual((chained(game), sc.zone(game, card)), (["AI2"], "discard_pile"))
        self.assertEqual(sc.texts(game)[-4:-1], ["预言鸟发动预知，将【铁索连环】（spades:J）交给曹操。", "曹操使用【铁索连环】。",
                                                 "孙权横置武将牌，进入连环状态。"])
        # 不眠, the seat not the person's own: asked one after the other, as a computer is
        game, card = chain_on_the_pile("hoothoot", "shan")
        me = ai.make_ai_policies(game.state.players, seed=20261211, difficulty=Difficulty("medium"))["P1"]
        game._by_computer = True
        route = Router({"bumian": "yes", "bumian:use": lambda request: me.choose_option(game.observation_for("P1"), request)})
        self.assertTrue(sc.play(game, "skill:bumian", route))
        self.assertEqual(seats_of(route, "bumian:use"), ((1, 2), SEATS_OFFERED))
        self.assertEqual((chained(game), sc.zone(game, card)), (["AI4"], "discard_pile"))
        self.assertEqual(sc.texts(game)[-2:], ["猫头夜鹰发动不眠，使用【铁索连环】。", "甄姬横置武将牌，进入连环状态。"])


# -- what a page shows: the two cues of the round -------------------------------------------------------------------


def setUpModule() -> None:
    """The table the tests below walk is made while the computer of the starting point of the plan of the AI sits at
    its seats (``tests/frozen_ai.py``): what is pinned there is what the model shows, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


class TheCuesTests(unittest.TestCase):
    """The card a 【火攻】 showed stands beside the trick -- and the person is then asked to pay one hand card of the
    suit it showed (2026-12-25), which shows its own card --, and the 【铁索连环】 a 重铸 throws away is shown: read
    off the model both pages draw, at the stop itself and as other seats read it."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.theme = presenter.Theme.load()

    def laid(self) -> Table:
        """A five-player table whose position is laid out by hand before the start: the person (孙权, the lord, whose
        turn comes first) holds a hearts 【火攻】, an 【铁索连环】 and a hearts 【桃】 to pay it with, 关羽 (AI1) one
        hearts 【桃】, nobody else anything."""
        table = Table(TableSetup(mode="five_player_identity", difficulty="medium", hero="sunquan", identity="lord",
                                 seed=20261207), presentation=True, pace=lambda kind: 1)
        engine = table._engine
        for player in engine.state.players:
            if player.player_id != "P1":
                set_hero(engine, player.player_id, OTHERS[int(player.player_id[2:]) - 1])
            for zone_id in (player.hand_zone_id, player.equipment_zone_id, player.judgment_zone_id):
                for card_id in tuple(engine._zone(zone_id).card_ids):
                    engine._discard_card(card_id)
        self.fire = put_hand(engine, "P1", "fire_attack", suit="hearts")
        self.chain = put_hand(engine, "P1", "iron_chain")
        self.shown = put_hand(engine, "AI1", "tao", suit="hearts")
        self.pay_card = put_hand(engine, "P1", "tao", suit="hearts")
        return table

    def to_the_play(self, table: Table):
        """Walked as a page walks it, the computer answering, up to the person's play phase."""
        transition = table.start()
        after, seen = 0, []
        for _ in range(100):
            request = transition.request
            self.assertIsNotNone(request, "the game ended before the person's play phase")
            model = presenter.game_view(table, self.theme, after=after)
            after = model["seq"]
            seen.append((model["seq"], model["stage"]["kind"]))
            if request.kind == "play" and request.seat == "P1":
                return transition, after, model, seen[:-1]
            transition = table.step(request.id, table.computer_answer(request))
        self.fail("no play phase of the person in 100 stops")

    def follow(self, table: Table, transition, after: int, action_id: str, wanted: str):
        """After the person's ``action_id``: every model up to the person's next stop, and at the stop whose stage is
        ``wanted`` the same moment as P1, the target and a seat with nothing to do with it read it."""
        transition = table.step(transition.request.id, {"type": "action", "id": action_id})
        kept, there = [], None
        for _ in range(100):
            request = transition.request
            model = presenter.game_view(table, self.theme, after=after)
            after = model["seq"]
            kept.append(model)
            if model["stage"]["kind"] == wanted and there is None:
                there = {seat: presenter.game_view(table, self.theme, seat=seat, after=0) for seat in ("P1", "AI1", "AI3")}
            if request is None or (request.kind in ("play", "prompt") and request.seat == "P1"):
                return kept, there
            transition = table.step(request.id, table.computer_answer(request))
        self.fail("the person was not asked again in 100 stops")

    def test_the_card_a_fire_attack_showed_stands_beside_the_trick_for_every_seat(self) -> None:
        table = self.laid()
        transition, after, model, seen = self.to_the_play(table)
        self.assertEqual(seen, [(5, "draw")])                # the lord's draw, then the person's play phase
        self.assertEqual([card["name"] for card in model["hand"]], ["青釭剑", "铁索连环", "火攻", "桃", "闪"])
        action_id = next(item["id"] for item in transition.request.actions if item["id"].startswith("play:fire_attack:"))
        self.assertEqual(action_id, f"play:fire_attack:{self.fire}:AI1")
        kept, there = self.follow(table, transition, after, action_id, "effect")
        self.assertEqual([(m["stage"]["kind"], m["request"]["kind"]) for m in kept],
                         [("play", "present"), ("effect", "present"), ("effect", "prompt")])
        stage = kept[1]["stage"]
        self.assertEqual({key: stage[key] for key in ("kind", "text", "line", "actor", "targets", "damage", "name")},
                         {"kind": "effect", "text": "关羽展示【桃】", "line": "关羽展示【桃】。", "actor": "AI1",
                          "targets": [], "damage": False, "name": None})
        self.assertEqual([(card["name"], card["kind"], card["suit"], card["rank"], card["id"]) for card in stage["cards"]],
                         [("火攻", "fire_attack", "hearts", "2", self.fire), ("桃", "tao", "hearts", "3", self.shown)])
        for seat, theirs in there.items():                   # the same stop as the target and a bystander read it
            self.assertEqual({key: theirs["stage"][key] for key in ("kind", "text", "actor", "targets", "damage")},
                             {"kind": "effect", "text": "关羽展示【桃】", "actor": "AI1", "targets": [], "damage": False},
                             seat)
            self.assertEqual([card["id"] for card in theirs["stage"]["cards"]], [self.fire, self.shown], seat)
        self.assertEqual([card["id"] for card in there["AI1"]["hand"]], [self.shown])     # shown, and still its own
        self.assertEqual([line["text"] for line in there["P1"]["log"][-3:]],
                         ["孙权使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【桃】。"])
        # the person is asked to pay one hand card of the hearts the 桃 showed, or not to (2026-12-25)
        request = kept[-1]["request"]
        self.assertEqual((request["kind"], request["prompt"], request["title"]),
                         ("prompt", "fire_attack_discard", "火攻"))
        self.assertEqual([(option["category"], option["label"]) for option in request["options"]],
                         [("pass", "不弃置"), ("discard", "弃置【桃】（hearts:4）")])
        transition = table.step(request["id"], {"type": "choice", "ids": [f"discard:{self.pay_card}"]})
        after = kept[-1]["seq"]
        rest = []
        for _ in range(100):
            step_request = transition.request
            model = presenter.game_view(table, self.theme, after=after)
            after = model["seq"]
            rest.append(model)
            if step_request is None or (step_request.kind == "play" and step_request.seat == "P1"):
                break
            transition = table.step(step_request.id, table.computer_answer(step_request))
        self.assertEqual([(m["stage"]["kind"], m["stage"]["text"]) for m in rest],
                         [("discard", "孙权弃置【桃】"), ("damage", "−1"),
                          ("result", "关羽受到孙权造成的1点火属性火攻伤害，体力降至3。"),
                          ("result", "关羽受到孙权造成的1点火属性火攻伤害，体力降至3。")])
        last = rest[-1]
        self.assertEqual(([card["name"] for card in last["hand"]], last["request"]["kind"]),
                         (["青釭剑", "铁索连环", "闪"], "play"))

    def test_the_fire_attack_declined_ends_without_a_damage(self) -> None:
        """The person answers 不弃置: the stage keeps the pair the show laid down, and the result says there was no
        effect (2026-12-25)."""
        table = self.laid()
        transition, after, _model, _seen = self.to_the_play(table)
        action_id = next(item["id"] for item in transition.request.actions if item["id"].startswith("play:fire_attack:"))
        kept, _there = self.follow(table, transition, after, action_id, "effect")
        request = kept[-1]["request"]
        transition = table.step(request["id"], {"type": "choice", "ids": ["pass"]})
        after = kept[-1]["seq"]
        rest = []
        for _ in range(100):
            step_request = transition.request
            model = presenter.game_view(table, self.theme, after=after)
            after = model["seq"]
            rest.append(model)
            if step_request is None or (step_request.kind == "play" and step_request.seat == "P1"):
                break
            transition = table.step(step_request.id, table.computer_answer(step_request))
        self.assertEqual([(m["stage"]["kind"], m["stage"]["text"], [card["name"] for card in m["stage"]["cards"]])
                          for m in rest],
                         [("result", "孙权没有弃置红桃♥的手牌，【火攻】没有效果。", ["火攻", "桃"]),
                          ("result", "孙权没有弃置红桃♥的手牌，【火攻】没有效果。", ["火攻", "桃"])])
        self.assertEqual([card["name"] for card in rest[-1]["hand"]], ["青釭剑", "铁索连环", "桃", "闪"])

    def test_the_chain_a_recast_throws_away_is_shown_for_every_seat(self) -> None:
        table = self.laid()
        transition, after, model, _seen = self.to_the_play(table)
        self.assertEqual([card["name"] for card in model["hand"]], ["青釭剑", "铁索连环", "火攻", "桃", "闪"])
        action_id = next(item["id"] for item in transition.request.actions if item["id"].startswith("recast:"))
        self.assertEqual(action_id, f"recast:{self.chain}")
        kept, there = self.follow(table, transition, after, action_id, "discard")
        self.assertEqual([(m["stage"]["kind"], m["request"]["kind"]) for m in kept],
                         [("discard", "present"), ("result", "present"), ("result", "play")])
        stage = kept[0]["stage"]
        self.assertEqual({key: stage[key] for key in ("kind", "text", "line", "actor", "targets", "damage", "name")},
                         {"kind": "discard", "text": "重铸【铁索连环】", "line": "孙权重铸【铁索连环】，摸一张牌。",
                          "actor": "P1", "targets": [], "damage": False, "name": None})
        self.assertEqual([(card["name"], card["id"]) for card in stage["cards"]], [("铁索连环", self.chain)])
        for seat, theirs in there.items():
            self.assertEqual((theirs["stage"]["kind"], theirs["stage"]["text"], [card["id"] for card in theirs["stage"]["cards"]]),
                             ("discard", "重铸【铁索连环】", [self.chain]), seat)
        self.assertEqual([line["text"] for line in there["P1"]["log"][-3:]],
                         ["孙权的回合开始。", "孙权摸了2张牌。", "孙权重铸【铁索连环】，摸一张牌。"])
        last = kept[-1]
        self.assertEqual(([card["name"] for card in last["hand"]], last["stage"]["kind"], last["stage"]["text"]),
                         (["青釭剑", "南蛮入侵", "火攻", "桃", "闪"], "result", "重铸【铁索连环】"))


# -- what a page shows: a 铁索连环 used at once takes one seat or two ---------------------------------------------------


CHAIN_AT_ONCE = {
    # the person (the lord, so that its turn is the first): its hero, its hand, the top of the draw pile from the top,
    # the action it plays, what it answers on the way, and the request at which the card is to be used
    "yuzhi": ("xatu", ("tao",), ("iron_chain", "tao"), "skill:yuzhi",
              {"yuzhi:say": ["trick"], "yuzhi:to": ["target:P1"], "ask:yuzhi": ["yes"]}, "yuzhi:use"),
    "dongzhi": ("mew", ("draw_two",), ("shan", "dilu", "iron_chain", "tao"), "play:draw_two", {"dongzhi": ["yes"]},
                "dongzhi:target"),
    "bumian": ("hoothoot", ("shan",), ("iron_chain", "tao"), "skill:bumian", {}, "bumian:use"),
}
"""Three ways a 铁索连环 comes to be used at once (2026-12-24): 预知 hands the person the card it revealed over a 桃
and may use at once; 动指 reveals on the draw pile the card that lies under what a 无中生有 drew; 不眠 gains it with
nothing usable in the hand shown."""


def chain_at_once(skill: str) -> Table:
    """A table of five, stopped where the person says whom a 【铁索连环】 is used at once on (``CHAIN_AT_ONCE``).  The
    position is laid out by hand around a real game: the person is the lord, so its turn is the first, and the other
    seats are ``OTHERS`` with nothing.  Walked as a page walks it to the person's play phase, where its hand is what the
    scene gives and the draw pile has the card where the skill finds it (the opening deal and the draw phase draw from
    the pile, so both are laid there); then the person's action is played and what it answers on the way is."""
    hero, hand, pile, action, answers, asked = CHAIN_AT_ONCE[skill]
    table = Table(TableSetup(mode="five_player_identity", difficulty="medium", hero=hero, identity="lord",
                             hero_pool="wild", seed=20261207), presentation=True, pace=lambda kind: 1)
    engine = table._engine
    for player in engine.state.players:
        if player.player_id != "P1":
            set_hero(engine, player.player_id, OTHERS[int(player.player_id[2:]) - 1])
        for zone_id in (player.hand_zone_id, player.equipment_zone_id, player.judgment_zone_id):
            for card_id in tuple(engine._zone(zone_id).card_ids):
                engine._discard_card(card_id)
    sc.give(engine, "P1", *hand)
    transition, stops = table.start(), 0
    while not (transition.request.kind == PLAY and transition.request.seat == "P1"):
        transition, stops = table.step(transition.request.id, table.computer_answer(transition.request)), stops + 1
        assert stops < 100, "the person's play phase did not come"
    for card_id in sc.cards(engine, "P1")[len(hand):]:      # what the draw phase drew (远视 skips it: nothing)
        engine._discard_card(card_id)
    sc.top(engine, *pile[2:])                              # what is drawn after the card that is to be shown
    sc.top(engine, *pile[:2])                              # what is drawn first (the card itself where nothing is)
    action_id = next(item["id"] for item in transition.request.actions if item["id"].startswith(action))
    transition = table.step(transition.request.id, {"type": "action", "id": action_id})
    for _ in range(60):
        request = transition.request
        assert request is not None, "the game ended"
        if request.kind == PROMPT and request.prompt == asked:
            return table
        mine = request.kind == PROMPT and request.prompt in answers
        transition = table.step(request.id, {"type": "choice", "ids": answers[request.prompt]} if mine
                                else table.computer_answer(request))
    raise AssertionError(f"never asked {asked}")


def chain_models() -> dict[str, dict]:
    """The models both pages draw at the three requests where a 【铁索连环】 is to be used at once -- ``yuzhi``,
    ``dongzhi`` and ``bumian`` (``CHAIN_AT_ONCE``); the page tests of the two pages are given them."""
    theme = presenter.Theme.load()
    return {skill: presenter.game_view(chain_at_once(skill), theme) for skill in CHAIN_AT_ONCE}


def turned_lines(table: Table) -> list[str]:
    """The lines of the table's log that turn a card (横置 / 重置)."""
    return [event["text"] for event in table.events("P1") if event["kind"] == "log" and "横置" in event["text"]]


def chained_now(table: Table) -> list[str]:
    return sorted(player.player_id for player in table._engine.state.players if table._engine.in_state(player.player_id, "chained"))


class TheChainUsedAtOnceOnThePageTests(unittest.TestCase):
    """What a page shows where a 铁索连环 is to be used at once (2026-12-24, the user's word: 使用应该是选择一名/两名角色):
    the request takes ONE seat or TWO -- the seats alone, no 重铸 (重铸不是使用); a click puts a seat down and the key
    that confirms is on from the first, sending what is down; a third seat takes the place of the first chosen; and the
    table takes two and refuses three.  What the pages draw of it was looked at, in the pictures of the round."""

    PLATES = [("target:P1", "P1"), ("target:AI4", "AI4"), ("target:AI3", "AI3"), ("target:AI1", "AI1"), ("target:AI2", "AI2")]
    """The options of each question: the five seats, in the order the framework lists them in this game (``kit.seats``)."""
    EVERYONE = ["P1", "AI4", "AI3", "AI1", "AI2"]
    SEVERAL = "（可以多选：选好以后点「确定」）"
    """What the page adds to the sentence of a question that takes several answers."""
    USE = "将【铁索连环】（♠J）用于…"
    PICKS = {"yuzhi": ("AI1", "AI3", "AI2"), "dongzhi": ("AI2", "AI4", "AI1"), "bumian": ("AI2", "P1", "AI3")}
    """The seats clicked in turn on each question; the third is the one that takes the first's place (or is not for clicking)."""
    MINE = {"yuzhi": "预言鸟", "dongzhi": "梦幻", "bumian": "猫头夜鹰"}
    NEXT = {"yuzhi": "yuzhi:rest", "dongzhi": "dongzhi:give", "bumian": "play"}
    """Where the person is stopped next after the card was used and the game walked on: what is left of the skill, or its play phase."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.theme = presenter.Theme.load()
        cls.models = chain_models()

    def test_the_request_takes_one_seat_or_two_and_offers_the_seats_alone(self) -> None:
        plain = [(seat, named, None) for seat, named in self.PLATES]
        for skill, prompt, title, message, least, options, places in (
            ("yuzhi", "yuzhi:use", "预知", self.USE, 1, plain, []),
            ("dongzhi", "dongzhi:target", "动指", "此牌的目标。", 1, plain, []),
            # 不眠's one 段: 取消 first, then the seats of its one place -- which takes one or two
            ("bumian", "bumian:use", "不眠", "展示的手牌中没有可以使用的牌；" + self.USE, 0,
             [("pass", None, None), *[(seat, named, 0) for seat, named in self.PLATES]], [("bumian:use", 1, 2, "seats")]),
        ):
            with self.subTest(skill=skill):
                request = self.models[skill]["request"]
                self.assertEqual((request["kind"], request["prompt"], request["title"], request["message"], request["min"], request["max"]),
                                 ("prompt", prompt, title, message, least, 2))
                self.assertEqual([(option["id"], option["seat"], option.get("slot")) for option in request["options"]], options)
                self.assertEqual([(place["kind"], place["least"], place["most"], place["sort"]) for place in request["context"].get("segment", ())],
                                 places)

    def test_a_click_puts_a_seat_down_and_the_key_that_confirms_sends_one_or_two(self) -> None:
        own = "此牌的目标。" + self.SEVERAL
        for skill, down in (
            # per click: the plates marked, the plates still for clicking, the two lines of the hint, what is chosen
            ("yuzhi", (
                (["AI1"], self.EVERYONE, ("预知", self.USE + self.SEVERAL), ["target:AI1"]),
                (["AI3", "AI1"], self.EVERYONE, ("预知", self.USE + self.SEVERAL), ["target:AI1", "target:AI3"]),
                (["AI3", "AI2"], self.EVERYONE, ("预知", self.USE + self.SEVERAL), ["target:AI3", "target:AI2"]))),   # the third for the first
            ("dongzhi", (
                (["AI2"], self.EVERYONE, ("动指", own), ["target:AI2"]),
                (["AI4", "AI2"], self.EVERYONE, ("动指", own), ["target:AI2", "target:AI4"]),
                (["AI4", "AI1"], self.EVERYONE, ("动指", own), ["target:AI4", "target:AI1"]))),
            # the 段: its own words say who is chosen; with two down only those two are for clicking (to let one go)
            ("bumian", (
                (["AI2"], self.EVERYONE, ("已选张飞", "点「确定」，或再点一名角色"), ["target:AI2"]),
                (["P1", "AI2"], ["P1", "AI2"], ("已选张飞、猫头夜鹰", "点「确定」"), ["target:AI2", "target:P1"]),
                (["P1", "AI2"], ["P1", "AI2"], ("已选张飞、猫头夜鹰", "点「确定」"), ["target:AI2", "target:P1"]))),
        ):
            with self.subTest(skill=skill):
                model = self.models[skill]
                choice = presenter.Choice()
                choice.sync(model)
                view = presenter.plan(model, choice)
                self.assertEqual((choice.chosen, view["useOn"], view["answer"], view["targetable"], view["targeted"]),
                                 ([], False, None, self.EVERYONE, []))
                # no button on the line: the seats are answered on their plates; 取消 is on from the start of a 段 alone
                self.assertEqual((view["buttons"], view["hint"], view["word"], view["cancelOn"]),
                                 ([], model["request"]["title"], "确定", skill == "bumian"))
                for seat, (marked, for_clicking, (hint, detail), chosen) in zip(self.PICKS[skill], down):
                    self.assertIsNone(presenter.click_seat(model, choice, seat))      # a click answers nothing: 确定 sends it
                    view = presenter.plan(model, choice)
                    self.assertEqual((choice.chosen, view["useOn"], view["targeted"], view["targetable"], view["hint"], view["detail"]),
                                     (chosen, True, marked, for_clicking, hint, detail), seat)
                    self.assertEqual((view["answer"], view["buttons"]), ({"type": "choice", "ids": chosen}, []), seat)
                # the way out: 取消 of a plain question declines it; of a 段 it is its pass
                self.assertEqual(presenter.plan(model, choice)["decline"], {"type": "choice", "ids": ["pass"]} if skill == "bumian" else None)

    def test_the_table_takes_two_seats_and_refuses_three(self) -> None:
        theirs = {f"AI{index}": self.theme.data["heroes"][hero]["name"] for index, hero in enumerate(OTHERS, start=1)}
        turned = lambda seat: f"{self.MINE[skill] if seat == 'P1' else theirs[seat]}横置武将牌，进入连环状态。"  # noqa: E731
        for skill, picks in self.PICKS.items():
            first, second, third = picks
            least = 0 if skill == "bumian" else 1
            # a plain question is answered with its seats in the order it offered them; a 段 in the order they were chosen
            pair = (first, second) if skill == "bumian" else tuple(seat for seat in self.EVERYONE if seat in (first, second))
            for named, chained, seats in (((first, second, third), None, None), ((first,), [first], (first,)),
                                          ((first, second), sorted((first, second)), pair)):
                with self.subTest(skill=skill, named=named):
                    table = chain_at_once(skill)
                    request, before = table.pending, len(turned_lines(table))
                    if len(named) == 3:
                        with self.assertRaises(Refused) as refused:
                            table.step(request.id, {"type": "choice", "ids": [f"target:{seat}" for seat in named]})
                        self.assertEqual((refused.exception.reason, refused.exception.detail, table.pending.id),
                                         ("bad_count", f"3 chosen; between {least} and 2", request.id))
                        self.assertEqual((chained_now(table), turned_lines(table)[before:]), ([], []))
                        continue
                    transition = table.step(request.id, {"type": "choice", "ids": [f"target:{seat}" for seat in named]})
                    for _ in range(40):                      # walked on as a page is, to the person's next stop
                        if transition.request is None or (transition.request.kind in (PLAY, PROMPT) and transition.request.seat == "P1"):
                            break
                        transition = table.step(transition.request.id, table.computer_answer(transition.request))
                    self.assertEqual((chained_now(table), turned_lines(table)[before:]), (chained, [turned(seat) for seat in seats]))
                    self.assertEqual(transition.request.prompt if transition.request.kind == PROMPT else "play", self.NEXT[skill])


if __name__ == "__main__":
    unittest.main()
