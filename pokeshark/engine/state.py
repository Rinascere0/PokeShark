"""Base in-memory state contracts. Rule resolution is intentionally absent."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.random_stream import FixedSeedRandom, RandomStreamSnapshot


class ControlType(StrEnum):
    HUMAN = "human"
    AI = "ai"


class GamePhase(StrEnum):
    PREPARATION = "preparation"
    JUDGMENT = "judgment"
    DRAW = "draw"
    PLAY = "play"
    DISCARD = "discard"
    END = "end"


class ZoneKind(StrEnum):
    DRAW_PILE = "draw_pile"
    DISCARD_PILE = "discard_pile"
    HAND = "hand"
    EQUIPMENT = "equipment"
    JUDGMENT = "judgment"
    RESOLVING = "resolving"
    RESPONSE = "response"
    TEMPORARY = "temporary"
    PILE = "pile"
    ENVIRONMENT = "environment"
    """An environment area (the draft's 1.8, since 2026-12-23): the weather and the terrain of the whole table, and the
    hazard and the aura of each character -- one zone a slot (``engine/environment.py``).  Independent of the regular
    areas and of the piles: a card lies there as what is set over the table, and nothing that reads a hand, an
    equipment area, a judgement area or a pile reads it."""


class Visibility(StrEnum):
    PUBLIC = "public"
    OWNER_ONLY = "owner_only"
    HIDDEN = "hidden"


@dataclass(slots=True)
class CardInstance:
    card_id: str
    definition_id: str
    zone_id: str
    owner_id: str | None = None
    controller_id: str | None = None
    visibility: Visibility = Visibility.HIDDEN
    temporary_marks: set[str] = field(default_factory=set)


@dataclass(slots=True)
class ZoneState:
    zone_id: str
    kind: ZoneKind
    owner_id: str | None = None
    card_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PlayerState:
    player_id: str
    seat_index: int
    control: ControlType
    hero_id: str
    identity: str | None
    identity_public: bool
    hp: int
    max_hp: int
    alive: bool = True
    armour: int = 0
    """Armour: a count beside the vigour, at most 5.  Damage takes it first, what is left takes the vigour;
    losing vigour directly does not touch it, healing does not refill it.  No hero of the tables has any yet:
    zero everywhere, so a recorded game keeps its digest."""
    hand_zone_id: str = ""
    equipment_zone_id: str = ""
    judgment_zone_id: str = ""
    public_marks: set[str] = field(default_factory=set)
    flags: dict[str, Any] = field(default_factory=dict, metadata={"digest": "default"})
    """What the skills of the wild kingdom keep of this hero (``engine/skills/rules.py``): the skills it gained and
    lost, how often it used each, whether its card is turned over, the states it is in.  Empty while no skill touched
    it: added after the corpus was recorded, and left out of a game's digest while it is empty."""
    bench_hero_ids: tuple[str, ...] = field(default=(), metadata={"digest": "default"})
    """The heroes of the arena (擂台) that wait to mount this seat, in the order they mount.  Empty in every other
    mode: added after the corpora were recorded, and left out of a game's digest while it is empty.  What a seat
    keeps there is hidden from the others: the observation of a seat never names it (``engine/observation.py``)."""


@dataclass(slots=True)
class EventFrame:
    event_id: str
    event_type: str
    actor_id: str | None = None
    target_ids: tuple[str, ...] = ()
    status: str = "pending"
    resume_cursor: int = 0
    parent_event_id: str | None = None


@dataclass(slots=True)
class GameState:
    mode_id: str
    players: list[PlayerState]
    cards: dict[str, CardInstance]
    zones: dict[str, ZoneState]
    random_stream: FixedSeedRandom
    phase: GamePhase = GamePhase.PREPARATION
    current_player_id: str | None = None
    turn_number: int = 0
    round_number: int = 0
    """The round: one cycle of the fixed seating, normal turns only (an extra turn does not advance it).  A skill
    counts "每轮限 N 次" by it (``rules._scope_key("round")``).  Not in a snapshot: it follows from the game's
    course, and the digests of the recorded games stay what they were."""
    card_packs: tuple[str, ...] = field(default=(), metadata={"digest": "default"})
    """The packs of cards the game was laid out with (``data/packs.CARD_PACKS``: 万象天境), by id.  Empty where none is:
    the deck is the rules' alone, there is no environment area, and the rules count three kinds of cards (the draft's 1.8: 未开启
    环境模块时仍按原三类计算).  A recorded game names none, so its digest is what it was."""
    leaders: tuple[str, ...] = field(default=(), metadata={"digest": "default"})
    """The seats designated their region's leader (the draft's 1.7, 2026-12-23): a legendary of the pack L00 has
    its legendary skills enabled while it is the lord or stands in this.  Empty in a game nobody designated one
    in, so the digests of the recorded games say what they said."""
    disguise_by_hero: dict[str, str] = field(default_factory=dict, metadata={"digest": "never"})
    """The arena's disguises: for a hero of a seat's roster that hides behind another's face (索罗亚克's 幻影),
    which hero that is -- known when the roster is laid out, so that a replay comes to the same, and applied when
    the hero mounts (``engine/gameplay.py``).  Not in a game's digest: the mounted hero's disguise already stands
    in its ``flags`` (``digest`` ``default``), so a game that hides holds the fact twice would say so twice."""
    event_stack: list[EventFrame] = field(default_factory=list)
    result: str | None = None
    end_reason: str | None = None
    state_version: int = 1


@dataclass(frozen=True, slots=True)
class ZoneSnapshot:
    zone_id: str
    kind: ZoneKind
    owner_id: str | None
    card_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    player_id: str
    seat_index: int
    control: ControlType
    hero_id: str
    identity: str | None
    identity_public: bool
    hp: int
    max_hp: int
    alive: bool
    hand_zone_id: str
    equipment_zone_id: str
    judgment_zone_id: str
    public_marks: tuple[str, ...]
    flags: dict[str, Any] = field(default_factory=dict, metadata={"digest": "default"})
    armour: int = field(default=0, metadata={"digest": "default"})
    bench_hero_ids: tuple[str, ...] = field(default=(), metadata={"digest": "default"})


@dataclass(frozen=True, slots=True)
class EventSnapshot:
    event_id: str
    event_type: str
    actor_id: str | None
    target_ids: tuple[str, ...]
    status: str
    resume_cursor: int
    parent_event_id: str | None


@dataclass(frozen=True, slots=True)
class CardInstanceSnapshot:
    card_id: str
    definition_id: str
    zone_id: str
    owner_id: str | None
    controller_id: str | None
    visibility: Visibility
    temporary_marks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GameStateSnapshot:
    state_version: int
    mode_id: str
    phase: GamePhase
    current_player_id: str | None
    turn_number: int
    players: tuple[PlayerSnapshot, ...]
    cards: tuple[CardInstanceSnapshot, ...]
    zones: tuple[ZoneSnapshot, ...]
    event_stack: tuple[EventSnapshot, ...]
    random_state: RandomStreamSnapshot
    result: str | None
    end_reason: str | None
    disguise_by_hero: dict[str, str] = field(default_factory=dict, metadata={"digest": "never"})


def assert_card_zone_invariant(state: GameState) -> None:
    """Every registered physical card must be referenced by exactly one zone."""
    seen: dict[str, int] = {}
    for zone_id, zone in state.zones.items():
        if zone.zone_id != zone_id:
            raise ValueError(f"zone key mismatch: {zone_id}")
        for card_id in zone.card_ids:
            if card_id not in state.cards:
                raise ValueError(f"unknown card in zone {zone_id}: {card_id}")
            if state.cards[card_id].zone_id != zone_id:
                raise ValueError(f"card {card_id} zone field does not match {zone_id}")
            seen[card_id] = seen.get(card_id, 0) + 1
    missing = set(state.cards) - set(seen)
    repeated = {card_id for card_id, count in seen.items() if count != 1}
    if missing or repeated:
        raise ValueError(f"card-zone invariant failed; missing={sorted(missing)}, repeated={sorted(repeated)}")
    for player in state.players:
        for zone_id in (player.hand_zone_id, player.equipment_zone_id, player.judgment_zone_id):
            if zone_id not in state.zones:
                raise ValueError(f"player {player.player_id} references unknown zone {zone_id}")


def skills_of(player: PlayerState) -> tuple[str, ...]:
    """The skills ``player`` has now, by the names the rules know them by: those of its hero in its order, without the
    ones it lost, and then the ones it gained in the order it gained them."""
    change = player.flags.get("skills")
    base = tuple(skill_id.rsplit(".", 1)[-1] for skill_id in HERO_BY_ID[player.hero_id].skill_ids)
    if not change:
        return base
    lost = set(change.get("lost", ()))
    gained = tuple(skill_id for skill_id in change.get("gained", ()) if skill_id not in lost and skill_id not in base)
    return tuple(skill_id for skill_id in base if skill_id not in lost) + gained


def pile_zones(state: GameState, player: PlayerState) -> tuple[ZoneState, ...]:
    """The piles over ``player``'s card, each a zone of its own (泥, 气, ...), in the order their names sort."""
    return tuple(sorted((zone for zone in state.zones.values()
                         if zone.kind is ZoneKind.PILE and zone.owner_id == player.player_id),
                        key=lambda zone: zone.zone_id))


def snapshot_game_state(state: GameState) -> GameStateSnapshot:
    return GameStateSnapshot(
        state_version=state.state_version,
        mode_id=state.mode_id,
        phase=state.phase,
        current_player_id=state.current_player_id,
        turn_number=state.turn_number,
        players=tuple(PlayerSnapshot(
            player_id=player.player_id, seat_index=player.seat_index,
            control=player.control, hero_id=player.hero_id,
            identity=player.identity, identity_public=player.identity_public,
            hp=player.hp, max_hp=player.max_hp, alive=player.alive,
            hand_zone_id=player.hand_zone_id,
            equipment_zone_id=player.equipment_zone_id,
            judgment_zone_id=player.judgment_zone_id,
            public_marks=tuple(sorted(player.public_marks)),
            flags=copy.deepcopy(player.flags),       # apart from the player: a snapshot is compared with a later one
            armour=player.armour,
            bench_hero_ids=tuple(player.bench_hero_ids),
        ) for player in state.players),
        cards=tuple(CardInstanceSnapshot(
            card_id=card.card_id,
            definition_id=card.definition_id,
            zone_id=card.zone_id,
            owner_id=card.owner_id,
            controller_id=card.controller_id,
            visibility=card.visibility,
            temporary_marks=tuple(sorted(card.temporary_marks)),
        ) for card in sorted(state.cards.values(), key=lambda item: item.card_id)),
        zones=tuple(ZoneSnapshot(zone.zone_id, zone.kind, zone.owner_id, tuple(zone.card_ids))
                    for zone in sorted(state.zones.values(), key=lambda item: item.zone_id)),
        event_stack=tuple(EventSnapshot(
            event.event_id, event.event_type, event.actor_id, event.target_ids,
            event.status, event.resume_cursor, event.parent_event_id,
        ) for event in state.event_stack),
        random_state=state.random_stream.snapshot(),
        result=state.result,
        end_reason=state.end_reason,
        disguise_by_hero=dict(state.disguise_by_hero),
    )
