"""What the computer reads off what it is allowed to see: a card by its id, a player's equipment and skills, the kind
of an action, the worth of a card that is kept.  Pure functions of the observation (``engine/observation.py``); no
policy and no belief is here."""

from __future__ import annotations

from typing import Any

from pokeshark.engine.actions import GameAction
from pokeshark.engine.observation import ObservedPlayer, ObservationView
from pokeshark.engine.skills import SKILLS
from pokeshark.data.cards import CARD_BY_ID
from pokeshark.data.heroes import Faction, HERO_BY_ID


def _visible_definition(card_id):
    return CARD_BY_ID.get(card_id.removeprefix("card:")) if isinstance(card_id, str) else None


def _public_equipment(player: ObservedPlayer) -> set[str]:
    return {d.kind_id for cid in player.equipment_card_ids if (d := _visible_definition(cid))}


def _hero_has(player: ObservedPlayer, skill: str) -> bool:
    hero = HERO_BY_ID.get(player.hero_id)
    return bool(hero and any(s.rsplit(".", 1)[-1] == skill for s in hero.skill_ids))


def _attack_color(action: GameAction) -> str | None:
    materials = [_visible_definition(cid) for cid in _action_material_ids(action)]
    colors = {"black" if d.suit.value in {"spades", "clubs"} else "red" for d in materials if d}
    # Mixed-colour spear material produces a colourless virtual kill. Jijiang
    # providers are unknown at decision time: never assume their card colour.
    if action.intent.skill_id == "jijiang":
        return None
    return next(iter(colors)) if len(colors) == 1 else None


def _action_material_ids(action: GameAction) -> set[str]:
    intent = action.intent
    return set(intent.cost_card_ids) | ({intent.card_id} if intent.card_id else set())


def _distance_to(view: ObservationView, player_id: str) -> int | None:
    return dict(view.distances_from_viewer).get(player_id)


def _equipment_pressure(player: ObservedPlayer) -> int:
    value = 0
    for card_id in player.equipment_card_ids:
        definition = CARD_BY_ID.get(card_id.removeprefix("card:"))
        if not definition:
            continue
        if definition.kind_id in {"bagua_formation", "renwang_shield"}:
            value += 5
        elif definition.kind_id in {"jueying", "dilu", "zhuahuangfeidian", "chitu", "dayuan", "zixing"}:
            value += 1
        else:
            value += 3
    return value


def _action_feature(action: GameAction) -> str:
    intent = action.intent
    action_id = action.action_id
    if intent.skill_id in SKILLS:
        # a skill of the wild kingdom: what it is like, where it says (杂耍 is a 杀)
        return SKILLS[intent.skill_id].ai_feature or intent.skill_id
    if intent.skill_id:
        key = intent.skill_id.rsplit(".", 1)[-1]
        return {
            "yingzi": "yingzi", "zhiheng": "zhiheng", "fanjian": "fanjian",
            "wusheng": "wusheng", "qixi": "qixi", "rende": "rende",
            "qingnang": "qingnang", "biyue": "biyue", "tieji": "tieji",
            "jijiang": "jijiang", "guicai": "guicai",
        }.get(key, key)
    if action_id.startswith("equip:"):
        kind_id = action_id.split(":", 2)[1]
        if kind_id in {"bagua_formation", "renwang_shield"}:
            return "equip_armor"
        if kind_id in {"jueying", "dilu", "zhuahuangfeidian", "chitu", "dayuan", "zixing"}:
            return "equip_mount"
        return "equip_weapon"
    for prefix, feature in (
        ("play:tao", "peach"), ("play:draw_two", "draw_two"),
        ("play:kill", "kill"), ("play:duel", "duel"),
        ("play:barbarians", "barbarians"), ("play:arrows", "arrows"),
        ("play:harvest", "harvest"), ("play:dismantle", "dismantle"),
        ("play:steal", "steal"), ("play:indulgence", "indulgence"),
        ("play:peach_garden", "peach_garden"),
    ):
        if action_id.startswith(prefix):
            return feature
    return "other"


_CARD_VALUES = {"tao": 10, "shan": 9, "sha": 8, "sha_fire": 8, "sha_thunder": 8, "jiu": 6,
                "negate": 7, "draw_two": 7, "duel": 6, "indulgence": 6, "bingliang": 6,
                "fire_attack": 5, "iron_chain": 4}


def _card_value(card_id: Any) -> int:
    """What keeping a card is worth when a choice costs cards: by its kind, 3 for any other."""
    if isinstance(card_id, str):
        definition = CARD_BY_ID.get(card_id.removeprefix("card:"))
        if definition:
            return _CARD_VALUES.get(definition.kind_id, 3)
    return 3


def _known_allies(identity: str | None, other_identity: str | None) -> bool:
    if identity is None or other_identity is None:
        return False
    if identity in {"lord", "loyalist"}:
        return other_identity in {"lord", "loyalist"}
    if identity == "rebel":
        return other_identity == "rebel"
    if identity in {"player_side", "ai_side", "opposing_side"}:
        return identity == other_identity
    return identity == other_identity


def _threat_value(player: ObservedPlayer) -> int:
    hero = HERO_BY_ID.get(player.hero_id)
    skill_count = len(hero.skill_ids) if hero else 0
    return min(12, 2 + skill_count + (2 if player.hp <= 2 else 0)
               + (1 if player.hand_count >= 4 else 0)
               + min(4, _equipment_pressure(player)))


STRENGTH_VIGOUR = 1.0
STRENGTH_CARD = 0.4
STRENGTH_WORN = 0.4
STRENGTH_HAND_MOST = 8
"""How a seat's strength (场况) is weighed: a point of vigour (its armour with it), 0.4 a card of the hand to eight,
0.4 a piece of its equipment.  Fitted on 29,440 turns of 1,200 all-computer games of the master of 2026-12-28 (the
round's ``tmp/fit_strength.py``): the difference between the two sides' strength says which side wins best at these
weights -- a loss of 0.457 against 0.484 for vigour alone and 0.669 for knowing nothing -- and the best is a flat
country from 0.3 to 0.5 for each, early in a game and late alike.  A card and a piece of equipment are worth two fifths
of a vigour; nothing else of a seat (its hero, its skills) is counted."""


def seat_strength(player: ObservedPlayer) -> float:
    """How much a seat has left to fight with (场况): its vigour, its hand and what it wears, by the weights above.
    A seat that fell has none."""
    if not player.alive:
        return 0.0
    return (STRENGTH_VIGOUR * (max(0, player.hp) + player.armour)
            + STRENGTH_CARD * min(player.hand_count, STRENGTH_HAND_MOST)
            + STRENGTH_WORN * len(player.equipment_card_ids))


def judgment_kinds(player: ObservedPlayer) -> set[str]:
    """The kinds the cards of a seat's judgement area are there as: what a skill lent a card (``judgment_used_as``),
    else its own face -- what they are judged as and what 无懈可击 answers (since 2026-12-16, PENDING 91's half of the
    computer)."""
    cards = player.judgment_card_ids
    # a view made by hand (a test's seat with judgement cards put in) says nothing of what they were used as
    used_as = player.judgment_used_as if len(player.judgment_used_as) == len(cards) else (None,) * len(cards)
    return {(used_as[index] or definition.kind_id) for index, card_id in enumerate(cards)
            if (definition := _visible_definition(card_id))}


def call_may_be_answered(view: ObservationView, skill: str) -> bool:
    """Whether the lord's call -- 护驾 asks a hero of 魏 for a 闪, 激将 a hero of 蜀 for a 杀 -- has a seat that could
    answer it: another living hero of that kingdom with a card in its hand.  What those cards are the lord cannot
    see; this is all it can know."""
    faction = Faction.WEI if skill == "hujia" else Faction.SHU
    return any(player.alive and player.player_id != view.viewer_id and player.hand_count > 0
               and (hero := HERO_BY_ID.get(player.hero_id)) is not None and hero.faction is faction
               for player in view.players)
