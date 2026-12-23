"""Information-limited player and AI observation projection."""

from __future__ import annotations

from dataclasses import dataclass

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.state import GamePhase, GameState, PlayerState, Visibility, ZoneKind, pile_zones, skills_of


@dataclass(frozen=True, slots=True)
class PublicActionRecord:
    """A public action summary with no physical card id or private context."""

    turn_number: int
    actor_id: str
    kind_id: str
    target_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ObservedPlayer:
    player_id: str
    seat_index: int
    control: str
    hero_id: str
    identity: str | None
    hp: int
    max_hp: int
    alive: bool
    hand_count: int
    own_hand_card_ids: tuple[str, ...] | None
    equipment_card_ids: tuple[str, ...]
    judgment_card_ids: tuple[str, ...]
    public_marks: tuple[str, ...]
    armour: int = 0
    """Its armour (the draft's 护甲): the count beside the vigour that damage takes first."""
    skills: tuple[str, ...] = ()
    """The skills the seat has now, by the names the rules know them by (``state.skills_of``): its hero's that it still
    has and the ones it gained.  Of a seat that hides behind another hero (幻影) the others are told the skills of
    that hero, as they are told its name."""
    gained: tuple[str, ...] = ()
    """Of ``skills``, the ones that were not its hero's own (shown as gained)."""
    lost: tuple[str, ...] = ()
    """Its hero's skills it lost."""
    used: tuple[str, ...] = ()
    """The skills it used in this game at least once (a limited or an awaken one is spent then)."""
    piles: tuple["ObservedPile", ...] = ()
    """The piles laid over its card (泥, 气, ...)."""
    states: tuple[str, ...] = ()
    """What is true of it that a page shows beside the piles (沙隐, 专爱, ...): ``data.marks.STATES``."""
    turned_over: bool = False
    """Its card lies face down: its next turn is skipped."""
    cut_card_id: str | None = None
    """The card marked 切裂 of its areas (利刃) where the viewer may see it: in its equipment, or in the viewer's own hand."""
    judgment_used_as: tuple[str | None, ...] = ()
    """Of ``judgment_card_ids``, one for each: the kind a skill lent the card as where one did (国色: a diamond card
    laid in as a 乐不思蜀), else None -- the card is judged, answered with 无懈可击 and counted as what it was used as
    (the engine's ``_delayed_as``), whatever its own face.  Told since 2026-12-16 (#30); a view made without it says
    nothing, and every card is taken for what it is."""


@dataclass(frozen=True, slots=True)
class ObservedPile:
    pile_id: str
    card_ids: tuple[str, ...]
    """The cards of the pile the viewer may see, in order (the first laid first)."""
    hidden: int
    """How many of its cards the viewer may not see."""


@dataclass(frozen=True, slots=True)
class ObservedEnvironment:
    """An environment that stands (the pack 万象天境, ``engine/environment.py``): which slot, of what kind, its card where
    it is one (None where a skill set it), who set it, whom it stands over (None: the whole table) and how many normal
    turns of its anchor are left before it is gone."""
    slot: str
    kind_id: str
    card_id: str | None
    setter_id: str
    target_id: str | None
    remaining: int


@dataclass(frozen=True, slots=True)
class ObservationView:
    viewer_id: str
    mode_id: str
    phase: GamePhase
    current_player_id: str | None
    turn_number: int
    players: tuple[ObservedPlayer, ...]
    discard_card_ids: tuple[str, ...]
    draw_pile_count: int
    public_actions: tuple[PublicActionRecord, ...] = ()
    distances_from_viewer: tuple[tuple[str, int], ...] = ()
    environments: tuple[ObservedEnvironment, ...] = ()
    """The environments that stand, in the order of the slots: none where the pack is off or nothing is set yet."""


def _seen(state: GameState, card_id: str, viewer_id: str) -> bool:
    """Whether the viewer may look at the card's face: it lies open, or it is the viewer's own (a pile laid face down
    where only the one who laid it looks, 分析 and 灾厄)."""
    card = state.cards[card_id]
    return card.visibility is Visibility.PUBLIC or (card.visibility is Visibility.OWNER_ONLY and card.owner_id == viewer_id)


def _hiding(state: GameState, player: PlayerState, viewer_id: str) -> bool:
    """Whether the seat hides behind another hero's face from the viewer (幻影): the viewer is not the seat itself,
    the disguise stands and is not seen through."""
    return player.player_id != viewer_id and bool(player.flags.get("disguise")) and not player.flags.get("disguise_over")


def _skills_shown(state: GameState, player: PlayerState, viewer_id: str) -> tuple[str, ...]:
    if not _hiding(state, player, viewer_id):
        return skills_of(player)
    disguise = HERO_BY_ID[str(player.flags["disguise"])]
    return tuple(skill_id.rsplit(".", 1)[-1] for skill_id in disguise.skill_ids)


def _gained_shown(state: GameState, player: PlayerState, viewer_id: str) -> tuple[str, ...]:
    if _hiding(state, player, viewer_id):
        return ()
    change = player.flags.get("skills") or {}
    base = {skill_id.rsplit(".", 1)[-1] for skill_id in HERO_BY_ID[player.hero_id].skill_ids}
    return tuple(skill_id for skill_id in change.get("gained", ()) if skill_id not in base and skill_id not in change.get("lost", ()))


def _lost_shown(state: GameState, player: PlayerState, viewer_id: str) -> tuple[str, ...]:
    if _hiding(state, player, viewer_id):
        return ()
    return tuple((player.flags.get("skills") or {}).get("lost", ()))


def _states_shown(state: GameState, player: PlayerState, viewer_id: str) -> tuple[str, ...]:
    states = tuple(player.flags.get("states", ()))
    if _hiding(state, player, viewer_id) and "disguised" in states:
        return tuple(state_id for state_id in states if state_id != "disguised")     # its own knows it hides; the others are not told
    return states


def _piles_shown(state: GameState, player: PlayerState, viewer_id: str) -> tuple[ObservedPile, ...]:
    found = []
    for zone in pile_zones(state, player):
        seen = tuple(card_id for card_id in zone.card_ids if _seen(state, card_id, viewer_id))
        found.append(ObservedPile(zone.zone_id.split(".", 1)[1], seen, len(zone.card_ids) - len(seen)))
    return tuple(found)


def _cut_is_seen(state: GameState, player: PlayerState, viewer_id: str) -> bool:
    """The card marked 切裂 lies in the seat's equipment (open), or in a hand -- which only its holder looks at."""
    card_id = player.flags.get("cut_card")
    if card_id is None or card_id not in state.cards:
        return False
    return state.cards[card_id].zone_id == player.equipment_zone_id or player.player_id == viewer_id


def make_observation(
    state: GameState,
    viewer_id: str,
    *,
    public_actions: tuple[PublicActionRecord, ...] = (),
    distances_from_viewer: tuple[tuple[str, int], ...] = (),
    delayed_as: dict[str, str] | None = None,
    environments: tuple = (),
) -> ObservationView:
    """The view of ``viewer_id``.  ``delayed_as`` is the engine's record of what a card lying in a judgement zone was
    used as (a skill may lend a card another kind); without it the view tells each card by its own face.
    ``environments`` is what the engine has standing (``environment.environments_view``); without it the view says
    none stands."""
    viewer = next((player for player in state.players if player.player_id == viewer_id), None)
    if viewer is None:
        raise ValueError(f"unknown viewer: {viewer_id}")

    observed_players: list[ObservedPlayer] = []
    for player in state.players:
        hand = state.zones[player.hand_zone_id].card_ids
        equipment = state.zones[player.equipment_zone_id].card_ids
        judgment = state.zones[player.judgment_zone_id].card_ids
        own_hand = tuple(hand) if player.player_id == viewer_id else None
        visible_identity = (
            player.identity
            if player.player_id == viewer_id or player.identity_public or not player.alive
            else None
        )
        observed_players.append(ObservedPlayer(
            player_id=player.player_id,
            seat_index=player.seat_index,
            control=player.control.value,
            hero_id=(str(player.flags["disguise"]) if player.flags.get("disguise") and not player.flags.get("disguise_over")
                     and player.player_id != viewer_id else player.hero_id),
            identity=visible_identity,
            hp=player.hp,
            max_hp=player.max_hp,
            alive=player.alive,
            hand_count=len(hand),
            armour=player.armour,
            own_hand_card_ids=own_hand,
            equipment_card_ids=tuple(equipment),
            judgment_card_ids=tuple(judgment),
            public_marks=tuple(sorted(player.public_marks)),
            skills=_skills_shown(state, player, viewer_id),
            gained=_gained_shown(state, player, viewer_id),
            lost=_lost_shown(state, player, viewer_id),
            used=tuple(skill_id for skill_id, entry in player.flags.get("uses", {}).items() if entry.get("game")),
            piles=_piles_shown(state, player, viewer_id),
            states=_states_shown(state, player, viewer_id),
            turned_over=bool(player.flags.get("turned_over")),
            cut_card_id=player.flags.get("cut_card") if _cut_is_seen(state, player, viewer_id) else None,
            judgment_used_as=tuple((delayed_as or {}).get(card_id) for card_id in judgment),
        ))

    draw_zone = next((zone for zone in state.zones.values() if zone.kind is ZoneKind.DRAW_PILE), None)
    discard_zone = next((zone for zone in state.zones.values() if zone.kind is ZoneKind.DISCARD_PILE), None)
    return ObservationView(
        viewer_id=viewer_id,
        mode_id=state.mode_id,
        phase=state.phase,
        current_player_id=state.current_player_id,
        turn_number=state.turn_number,
        players=tuple(observed_players),
        discard_card_ids=tuple(discard_zone.card_ids) if discard_zone else (),
        draw_pile_count=len(draw_zone.card_ids) if draw_zone else 0,
        public_actions=public_actions,
        distances_from_viewer=distances_from_viewer,
        environments=tuple(ObservedEnvironment(*item) for item in environments),
    )
