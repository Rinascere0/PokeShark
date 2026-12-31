"""Mode and game-setup constants; this module contains no game resolution."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Difficulty(StrEnum):
    SIMPLE = "simple"
    MEDIUM = "medium"
    HARD = "hard"


class HeroSelectionMethod(StrEnum):
    FREE_CHOICE = "free_choice"
    RANDOM_THREE_CHOOSE_ONE = "random_three_choose_one"
    FULL_RANDOM = "full_random"


class Identity(StrEnum):
    LORD = "lord"
    LOYALIST = "loyalist"
    REBEL = "rebel"
    TURNCOAT = "turncoat"


@dataclass(frozen=True, slots=True)
class ModeDefinition:
    mode_id: str
    name: str
    player_count: int
    ai_count: int
    seat_order: tuple[str, ...]
    opening_actor: str
    starting_hand_sizes: tuple[int, ...]
    random_seating: bool
    initial_seat_distance: int | None = None
    player_current_hp_delta: int = 0
    player_max_hp_delta: int = 0
    lord_current_hp_delta: int = 0
    lord_max_hp_delta: int = 0
    first_turn_draw_count: int | None = None
    lord_skills_enabled: bool = True
    identity_counts: tuple[tuple[Identity, int], ...] = ()
    identity_options: tuple[str, ...] = ()
    public_identity: bool = False
    seat_sides: tuple[str, ...] = ()
    """The side word of each seat, where a game's teams are fixed by seat (欢乐成双): empty where the sides are
    dealt (斗地主), are an identity game's, or do not exist (斗将).  Both of a seat's teammates read the same word,
    which is what the computer reads its own and others' side by (``ai_beliefs._team_probability``)."""


MODES: tuple[ModeDefinition, ...] = (
    ModeDefinition(
        mode_id="duel", name="狭路相逢（1v1）", player_count=2, ai_count=1,
        seat_order=("player", "ai_1"), opening_actor="random",
        starting_hand_sizes=(4, 4), random_seating=False, initial_seat_distance=1,
        first_turn_draw_count=1, lord_skills_enabled=False,
    ),
    ModeDefinition(
        mode_id="two_heroes", name="斗地主（1地主2农民）", player_count=3, ai_count=2,
        seat_order=("player", "ai_1", "ai_2"), opening_actor="landlord",
        starting_hand_sizes=(4, 4, 4), random_seating=False, initial_seat_distance=1,
        lord_max_hp_delta=1, lord_skills_enabled=False, public_identity=True,
    ),
    ModeDefinition(
        mode_id="happy_pair", name="欢乐成双（2v2）", player_count=4, ai_count=3,
        seat_order=("player", "ai_1", "ai_2", "ai_3"), opening_actor="player",
        starting_hand_sizes=(4, 4, 4, 5), random_seating=False, initial_seat_distance=1,
        first_turn_draw_count=1, lord_skills_enabled=False, public_identity=True,
        seat_sides=("player_side", "ai_side", "ai_side", "player_side"),
    ),
    ModeDefinition(
        mode_id="arena", name="擂台（1v1）", player_count=2, ai_count=1,
        seat_order=("player", "ai_1"), opening_actor="lord",
        starting_hand_sizes=(4, 4), random_seating=False, initial_seat_distance=1,
        first_turn_draw_count=1, lord_skills_enabled=False,
    ),
    ModeDefinition(
        mode_id="five_player_identity", name="尔虞我诈（五人身份）",
        player_count=5, ai_count=4,
        seat_order=("player", "seat_2", "seat_3", "seat_4", "seat_5"),
        opening_actor="lord", starting_hand_sizes=(4, 4, 4, 4, 4),
        random_seating=True, lord_current_hp_delta=1, lord_max_hp_delta=1,
        identity_counts=((Identity.LORD, 1), (Identity.LOYALIST, 1),
                         (Identity.REBEL, 2), (Identity.TURNCOAT, 1)),
        identity_options=("player_selects_identity", "random_identity_assignment"),
    ),
    ModeDefinition(
        mode_id="eight_player_identity", name="群雄逐鹿（八人身份）",
        player_count=8, ai_count=7,
        seat_order=("player", "seat_2", "seat_3", "seat_4", "seat_5",
                    "seat_6", "seat_7", "seat_8"),
        opening_actor="lord", starting_hand_sizes=(4, 4, 4, 4, 4, 4, 4, 4),
        random_seating=True, lord_current_hp_delta=1, lord_max_hp_delta=1,
        identity_counts=((Identity.LORD, 1), (Identity.LOYALIST, 2),
                         (Identity.REBEL, 4), (Identity.TURNCOAT, 1)),
        identity_options=("player_selects_identity", "random_identity_assignment"),
    ),
)

MODE_BY_ID = {mode.mode_id: mode for mode in MODES}


@dataclass(frozen=True, slots=True)
class PoolDefinition:
    pool_id: str
    name: str
    note: str


HERO_POOLS = (
    PoolDefinition("standard", "三国", "三国杀的二十五个武将"),
    PoolDefinition("wild", "宝可梦", "以宝可梦命名的八十五个武将"),
    PoolDefinition("all", "全部", "两类武将都有，电脑的武将从里面抽"),
)
"""Which heroes a game is laid out from.  The rules draw the computer's heroes from the pool the set-up names, and
the player's hero has to be in it (``heroes_of_pool`` says which they are).  ``standard`` is the pool of the rules as
they were taken over, and the one a set-up that names none gets; ``wild`` is the heroes named after Pokémon (the wild
kingdom); ``all`` is for the corpus of their skills, which lays its games out from both.

A pool of the wild kingdom may name its packs (2026-12-15, the draft's section 6): ``wild+B00+E01`` is the heroes of
those two packs alone, in the order the data lists them.  Only the packs that are on are in the pool, and the packs
of heroes are the wild kingdom's -- with another pool they are not a pool.  A pack of cards (``packs.CARD_PACKS``:
万象天境, since 2026-12-23) stands beside any pool, ``standard+C01`` as ``wild+B00+C01``: it turns no hero on, and says
which cards the deck has (``engine/match.py``).  A set-up that names no pack of heroes gets every hero of the pool, as
before there were packs: a record, the corpus, the tests of the engine, and a page that kept ``wild`` -- and one that
names no pack of cards has the deck of the rules alone."""
STANDARD_POOL, WILD_POOL, ALL_POOLS = "standard", "wild", "all"
PACK_MARK = "+"
"""What follows the pool's name in a pool of packs: ``wild+B00+E01``."""
POOL_BY_ID = {pool.pool_id: pool for pool in HERO_POOLS}
PAGE_POOLS = (WILD_POOL, STANDARD_POOL)
"""The pools the set-up page offers, in the order it offers them (2026-12-11, what the user asked for: 宝可梦 or 三国);
the first is the one a page chooses where nothing was chosen.  ``all`` is not offered."""


def split_pool(pool_id: str) -> tuple[str, tuple[str, ...]]:
    """The pool a set-up names and the packs it turns on, as it wrote them: ``("wild", ("B00", "E01"))`` for
    ``wild+B00+E01``, ``("standard", ("C01",))`` for ``standard+C01``; no pack where none is named."""
    base, _, tail = pool_id.partition(PACK_MARK)
    return base, tuple(tail.split(PACK_MARK)) if tail else ()


def pool_of(pool_id: str, packs=()) -> str:
    """How a set-up writes the pool ``pool_id`` with these packs on: the packs in the order the data lists them
    (``wild+E01+B00`` and ``wild+B00+E01`` are one pool).  A pack of heroes is written beside the wild kingdom's pool
    alone -- beside another it would name no pool (``heroes_of_pool``) --, a pack of cards beside any (``standard+C01``).
    No pack named is the pool alone."""
    from pokeshark.data.packs import CARD_PACKS, PACKS

    beside = CARD_PACKS if pool_id != WILD_POOL else tuple(pack.pack_id for pack in PACKS)
    named = [pack.pack_id for pack in PACKS if pack.pack_id in set(packs) and pack.pack_id in beside]
    return pool_id + "".join(PACK_MARK + pack_id for pack_id in named)


def heroes_of_pool(pool_id: str) -> tuple[str, ...]:
    """The heroes of the pool, in the order the data lists them: the twenty-five the rules were taken with, the heroes
    of the wild kingdom -- every one, or those of the packs of heroes the pool names --, or both (``all``).  A pack of
    cards names no hero and changes nothing here.  A pool that is not one of these -- an unknown pack, a pack of heroes
    beside another pool than the wild kingdom's, a pack named twice, a mark with no pack after it, anything that is not
    a word -- is unknown."""
    from pokeshark.data.heroes import HEROES, STANDARD_HEROES          # here: the heroes do not name the packs
    from pokeshark.data.packs import CARD_PACKS, PACK_BY_ID, PACK_OF_HERO

    if not isinstance(pool_id, str):                 # as before there were packs: not a word is not a pool
        raise ValueError(f"unknown pool of heroes: {pool_id}")
    pool, packs = split_pool(pool_id)
    # a mark with no pack after it is not a pool either: ``wild+`` names nothing
    if PACK_MARK in pool_id and not packs:
        raise ValueError(f"unknown pool of heroes: {pool_id}")
    if packs and (len(set(packs)) != len(packs) or any(pack not in PACK_BY_ID for pack in packs)
                  or (pool != WILD_POOL and any(pack not in CARD_PACKS for pack in packs))):
        raise ValueError(f"unknown pool of heroes: {pool_id}")
    if pool == STANDARD_POOL:
        return tuple(hero.hero_id for hero in STANDARD_HEROES)
    if pool == WILD_POOL:
        wild = tuple(hero.hero_id for hero in HEROES if hero not in STANDARD_HEROES)
        # the packs of heroes alone say which heroes: a pool naming a pack of cards only has every hero (``wild+C01``)
        of_heroes = tuple(pack for pack in packs if pack not in CARD_PACKS)
        return tuple(hero_id for hero_id in wild if PACK_OF_HERO[hero_id] in of_heroes) if of_heroes else wild
    if pool == ALL_POOLS:
        return tuple(hero.hero_id for hero in HEROES)
    raise ValueError(f"unknown pool of heroes: {pool_id}")


@dataclass(frozen=True, slots=True)
class DifficultyDefinition:
    difficulty: Difficulty
    label: str


DIFFICULTIES = (
    DifficultyDefinition(Difficulty.SIMPLE, "简单"),
    DifficultyDefinition(Difficulty.MEDIUM, "中等"),
    DifficultyDefinition(Difficulty.HARD, "困难"),
)
