"""Full 25-hero match construction for the Stage 2 ruleset: the 108 cards as they were taken over, the 军争 52 beside them
since 2026-12-23, and the prints of the packs of cards that are on."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from pokeshark.engine.random_stream import FixedSeedRandom
from pokeshark.engine.state import CardInstance, ControlType, GamePhase, GameState, PlayerState, Visibility, ZoneKind, ZoneState
from pokeshark.data.cards import ALL_CARD_DEFINITIONS, CARD_DEFINITIONS
from pokeshark.data.heroes import HEROES, HERO_BY_ID, STANDARD_HEROES
from pokeshark.data.modes import ALL_POOLS, STANDARD_POOL, WILD_POOL, Difficulty, Identity, MODE_BY_ID, heroes_of_pool, split_pool
from pokeshark.engine.draft import ARENA_FIELD


HERO_IDS = tuple(hero.hero_id for hero in HEROES)
"""Every hero a seat may have."""

POOLS = {pool_id: heroes_of_pool(pool_id) for pool_id in (STANDARD_POOL, WILD_POOL, ALL_POOLS)}
"""Which heroes a game is laid out from, by the name of the pool: the twenty-five the rules were taken with, the
fifty of the wild kingdom, or both.  The computer's heroes are drawn from the pool the game names, and the player's
hero has to be in it."""


@dataclass(frozen=True, slots=True)
class MatchRoster:
    mode_id: str
    difficulty: Difficulty
    player_hero_id: str
    hero_ids: tuple[str, ...]
    identities: tuple[tuple[str, str], ...]
    seed: int
    hero_pool: str = "standard"
    disguise_hero_id: str | None = None
    """The second hero 索罗亚克 is dealt to hide behind (幻影); None where there is none at the table."""
    opening_seat: str | None = None
    """The seat that opens the arena's battle: the draft's lord (主公).  None in every other mode, where the
    mode's ``opening_actor`` says who opens."""


def deck_of(hero_pool: str) -> tuple[str, ...]:
    """The card packs the deck has, as the pool names them (``wild+B00+C01``, ``standard+C01``): those of the cards
    (万象天境); the packs of heroes say nothing of the deck.  None where the pool names none."""
    from pokeshark.data.packs import CARD_PACKS

    return tuple(pack_id for pack_id in split_pool(hero_pool)[1] if pack_id in CARD_PACKS)


def deck_definitions(card_packs: tuple[str, ...] = ()) -> tuple:
    """The cards of the deck: those of the rules (``CARD_DEFINITIONS``: the 108 as they were taken over and the 军争 52
    beside them since 2026-12-23), and the prints of the packs of cards that are on (each print's edition is its pack's
    id).  No pack: the rules' cards, in the order they were always dealt in."""
    if not card_packs:
        return CARD_DEFINITIONS
    rules = frozenset(definition.edition for definition in CARD_DEFINITIONS)
    return tuple(definition for definition in ALL_CARD_DEFINITIONS
                 if definition.edition in rules or definition.edition.value in card_packs)


def random_hero_candidates(random_stream: FixedSeedRandom) -> tuple[str, str, str]:
    candidates = list(POOLS["standard"])
    random_stream.shuffle(candidates)
    return tuple(candidates[:3])  # type: ignore[return-value]


def resolve_roster(
    *, mode_id: str, player_hero_id: str | None, seed: int,
    player_identity: Identity | None = None,
    difficulty: Difficulty = Difficulty.SIMPLE,
    hero_pool: str = "standard",
    hero_ids: tuple[str, ...] | None = None,
    identities: Mapping[str, str] | None = None,
    opening_seat: str | None = None,
) -> MatchRoster:
    """The roster of a game.  ``hero_ids`` given (the pick of heroes, ``engine/draft.py``): the hero of every seat
    as the draft chose it -- the person's first, then the computer seats' -- and ``identities`` the draft's; the
    heroes are then only checked (known, one each, one a seat), never drawn, and a hero of the pool is not asked
    of them: the lord's legendary draw may name a hero the pool does not hold.  ``player_hero_id`` is the drawn
    way: the person's own, the rest from the pool.  The arena (擂台) lays six out instead: the person's three in
    the order they mount, then the computer's three, and ``opening_seat`` (the draft's lord) opens the battle."""
    if mode_id not in MODE_BY_ID:
        raise ValueError(f"unknown mode: {mode_id}")
    mode = MODE_BY_ID[mode_id]
    random_stream = FixedSeedRandom(seed)
    disguise = None
    if mode_id == "arena":
        # the arena is played through its draft alone: six heroes, three a side, in mounting order
        if hero_ids is None:
            raise ValueError("the arena is played with the pick of heroes")
        if len(hero_ids) != 2 * ARENA_FIELD or len(set(hero_ids)) != 2 * ARENA_FIELD \
                or any(hero_id not in HERO_IDS for hero_id in hero_ids):
            raise ValueError("the heroes of the pick do not seat this mode")
        hero_ids = tuple(hero_ids)
        player_ids = ("P1", *(f"AI{index}" for index in range(1, mode.ai_count + 1)))
        if opening_seat not in player_ids:
            raise ValueError("the arena opens at the seat the draft's lord holds")
        if identities is None or set(identities) != set(player_ids):
            raise ValueError("the identities of the pick do not seat this mode")
        if "zoroark" in hero_ids:
            remaining = [hero_id for hero_id in (POOLS.get(hero_pool) or heroes_of_pool(hero_pool))
                         if hero_id not in hero_ids]
            random_stream.shuffle(remaining)
            disguise = remaining[0] if remaining else None
        return MatchRoster(mode_id, difficulty, hero_ids[0], tuple(hero_ids),
                           tuple((player_id, str(identities[player_id])) for player_id in player_ids),
                           seed, hero_pool, disguise, opening_seat)
    if hero_ids is not None:
        if len(hero_ids) != mode.player_count or len(set(hero_ids)) != len(hero_ids) \
                or any(hero_id not in HERO_IDS for hero_id in hero_ids):
            raise ValueError("the heroes of the pick do not seat this mode")
        hero_ids = tuple(hero_ids)
        if "zoroark" in hero_ids:
            # the pick's way: the disguise is the first hero the pool still holds
            remaining = [hero_id for hero_id in (POOLS.get(hero_pool) or heroes_of_pool(hero_pool))
                         if hero_id not in hero_ids]
            random_stream.shuffle(remaining)
            disguise = remaining[0] if remaining else None
    else:
        if player_hero_id not in HERO_IDS:
            raise ValueError("unknown hero")
        # the pool as the set-up wrote it: one of the three, or the wild kingdom with the packs it names on (not kept:
        # there are many such pools, and each is the heroes of its packs)
        heroes = POOLS.get(hero_pool) or heroes_of_pool(hero_pool)
        if player_hero_id not in heroes:
            raise ValueError("the hero is not in this pool of heroes")
        remaining = [hero_id for hero_id in heroes if hero_id != player_hero_id]
        random_stream.shuffle(remaining)
        hero_ids = (player_hero_id, *remaining[:mode.ai_count])
        if "zoroark" in hero_ids and len(remaining) > mode.ai_count:
            disguise = remaining[mode.ai_count]   # the hero after the last one dealt: 索罗亚克's disguise
    player_ids = ("P1", *(f"AI{index}" for index in range(1, mode.ai_count + 1)))
    if identities is not None:
        # the draft's identities, as they were drawn before anyone chose
        if set(identities) != set(player_ids):
            raise ValueError("the identities of the pick do not seat this mode")
        identity_by_player = {player_id: identities[player_id] for player_id in player_ids}
    elif mode.identity_counts:
        roles = [identity for identity, count in mode.identity_counts for _ in range(count)]
        if player_identity is not None:
            if player_identity not in roles:
                raise ValueError("identity is not available in this mode")
            roles.remove(player_identity)
            random_stream.shuffle(roles)
            identity_by_player = {"P1": player_identity}
            identity_by_player.update(zip(player_ids[1:], roles, strict=True))
        else:
            random_stream.shuffle(roles)
            identity_by_player = dict(zip(player_ids, roles, strict=True))
    elif mode.seat_sides:
        # the teams are fixed by seat (欢乐成双: the person and the fourth seat against the second and the third)
        identity_by_player = dict(zip(player_ids, mode.seat_sides, strict=True))
    elif mode_id == "two_heroes":
        roles = ["landlord", "peasant", "peasant"]
        random_stream.shuffle(roles)
        identity_by_player = dict(zip(player_ids, roles, strict=True))
    else:
        identity_by_player = {player_id: "opposing_side" for player_id in player_ids}
    identities_out = tuple((player_id, str(identity.value if isinstance(identity, Identity) else identity))
                           for player_id, identity in identity_by_player.items())
    return MatchRoster(mode_id, difficulty, hero_ids[0], tuple(hero_ids), identities_out, seed, hero_pool, disguise)


def create_match(
    roster: MatchRoster,
    *, human_player_ids: frozenset[str] = frozenset({"P1"}),
) -> GameState:
    mode = MODE_BY_ID[roster.mode_id]
    random_stream = FixedSeedRandom(roster.seed)
    player_ids = ["P1", *(f"AI{index}" for index in range(1, mode.ai_count + 1))]
    if mode.random_seating:
        random_stream.shuffle(player_ids)
    identity_by_player = dict(roster.identities)
    players: list[PlayerState] = []
    canonical_ids = ["P1", *(f"AI{index}" for index in range(1, mode.ai_count + 1))]
    arena = roster.mode_id == "arena"
    for seat_index, player_id in enumerate(player_ids):
        place = canonical_ids.index(player_id)
        hero_id = roster.hero_ids[place]
        if arena:
            # the arena lays six heroes out: the seat's own is the first of its side's three, the other two
            # wait on its bench in mounting order (engine/gameplay.py mounts them as the one before falls)
            hero_id = roster.hero_ids[place * ARENA_FIELD]
            bench = roster.hero_ids[place * ARENA_FIELD + 1:(place + 1) * ARENA_FIELD]
        identity = identity_by_player[player_id]
        hero = HERO_BY_ID[hero_id]
        max_hp = hero.base_hp
        if identity == Identity.LORD.value or (roster.mode_id == "two_heroes" and identity == "landlord"):
            # the identity game's lord and 斗地主's landlord (2026-12-17, the user's word: 地主应该多1体力上限)
            max_hp += mode.lord_max_hp_delta
        if roster.mode_id == "two_heroes" and identity == "landlord":
            # 飞扬 and 跋扈: the landlord's own, from the game's start (the rules know them by their short names)
            player_flags = {"skills": {"gained": {"feiyang": None, "bahu": None}}}
        players.append(PlayerState(
            player_id=player_id, seat_index=seat_index,
            control=ControlType.HUMAN if player_id in human_player_ids else ControlType.AI,
            hero_id=hero_id, identity=identity,
            identity_public=(mode.public_identity or identity == Identity.LORD.value),
            hp=max_hp, max_hp=max_hp, armour=HERO_BY_ID[hero_id].armour,
            hand_zone_id=f"{player_id}.hand",
            equipment_zone_id=f"{player_id}.equipment",
            judgment_zone_id=f"{player_id}.judgment",
            bench_hero_ids=tuple(bench) if arena else (),
            flags=player_flags if roster.mode_id == "two_heroes" and identity == "landlord" else {},
        ))
    zones: dict[str, ZoneState] = {
        "draw_pile": ZoneState("draw_pile", ZoneKind.DRAW_PILE),
        "discard_pile": ZoneState("discard_pile", ZoneKind.DISCARD_PILE),
        "resolving": ZoneState("resolving", ZoneKind.RESOLVING),
        "response": ZoneState("response", ZoneKind.RESPONSE),
    }
    for player in players:
        zones[player.hand_zone_id] = ZoneState(player.hand_zone_id, ZoneKind.HAND, player.player_id)
        zones[player.equipment_zone_id] = ZoneState(player.equipment_zone_id, ZoneKind.EQUIPMENT, player.player_id)
        zones[player.judgment_zone_id] = ZoneState(player.judgment_zone_id, ZoneKind.JUDGMENT, player.player_id)
    card_packs = deck_of(roster.hero_pool)
    cards = {
        f"card:{definition.definition_id}": CardInstance(
            card_id=f"card:{definition.definition_id}", definition_id=definition.definition_id,
            zone_id="draw_pile", visibility=Visibility.HIDDEN,
        ) for definition in deck_definitions(card_packs)
    }
    disguises: dict[str, str] = {}
    if roster.disguise_hero_id:
        # 索罗亚克 hides behind a second hero (幻影): which one is in its state, so that a replay comes to the same.
        # The arena names it for the whole roster (a bench hero mounts later), every other mode for the seated one
        disguises["zoroark"] = roster.disguise_hero_id
        for player in players:
            if player.hero_id == "zoroark":
                player.flags["disguise"] = roster.disguise_hero_id
    zones["draw_pile"].card_ids.extend(cards)
    random_stream.shuffle(zones["draw_pile"].card_ids)
    if roster.opening_seat is not None:
        current_player_id = roster.opening_seat
    elif mode.opening_actor == "random":
        current_player_id = random_stream.choice(tuple(player_ids))
    elif mode.opening_actor == "player":
        current_player_id = "P1"
    elif mode.opening_actor == "landlord":
        current_player_id = next(player.player_id for player in players if player.identity == "landlord")
    else:
        current_player_id = next(player.player_id for player in players if player.identity == Identity.LORD.value)
    state = GameState(
        mode_id=roster.mode_id, players=players, cards=cards, zones=zones,
        random_stream=random_stream, phase=GamePhase.PREPARATION,
        current_player_id=current_player_id, card_packs=card_packs,
        disguise_by_hero=disguises,
    )
    for player in players:
        hand_count = mode.starting_hand_sizes[player.seat_index]
        for _ in range(hand_count):
            card_id = zones["draw_pile"].card_ids.pop(0)
            state.cards[card_id].zone_id = player.hand_zone_id
            state.cards[card_id].owner_id = player.player_id
            state.cards[card_id].controller_id = player.player_id
            state.cards[card_id].visibility = Visibility.OWNER_ONLY
            zones[player.hand_zone_id].card_ids.append(card_id)
    return state
