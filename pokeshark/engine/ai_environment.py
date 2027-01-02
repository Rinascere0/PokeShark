"""What the computer thinks of the environments (the pack 万象天境, ``engine/environment.py``): what it is worth to
set one, and how the prompts of the environments are answered.  One rule for the three difficulties: they differ in
what they believe of the seats they cannot see, not in the rule.

A game without the pack never asks anything here, so neither corpus changes by this module.  The worths are a first
ruling from the cards' texts (2026-12-23; the weathers, the auras that serve their holder and the four tricks since
2027-01-03, when the user gave the pack new texts): a weather and a terrain take every seat the same way, so they are
worth what they do for the computer itself (大晴天 while no seat on its side wears 藤甲, 雪景 while its hand is one of
the least, 沙暴 while it is not the strongest); a hazard is worth what a blow at the seat is (``ai_cards._harm_score``),
by what the hazard finds there; an aura is worth what it does for a seat on the computer's side -- 黑雾 is worth a blow
at a seat against it that has skills to raise or lower a damage --; the tricks are worth what they take off and of
whom.  The arena says in time which of these is wrong (``docs/plans/AI_OPTIMIZATION.md``): no league was run for this
module yet."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID, SHA_KINDS, CardCategory
from pokeshark.engine.actions import DecisionRequest, GameAction
from pokeshark.engine.ai_beliefs import _team_probability, is_against, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, _harm_score, _kinds, _own
from pokeshark.engine.ai_answers import LIFE          # here lazily, as this module is: ai_answers is loaded first
from pokeshark.engine.ai_skills import FRESH, HEAL, kept_here
from pokeshark.engine.ai_view import _distance_to, _visible_definition
from pokeshark.engine.environment import ENVIRONMENT_KINDS
from pokeshark.engine.observation import ObservationView

_PLAYS = frozenset(ENVIRONMENT_KINDS) | {"rapid_spin", "defog", "heal_bell", "substitute"}
"""The kinds whose play is worth what ``environment_score`` says."""
_HURTS_THE_HOLDER = frozenset({"spikes", "stealth_rock", "toxic_spikes", "sticky_web", "sandstorm"})
"""What is worth taking off a seat on the computer's side (过河拆桥, 清除浓雾)."""
_PROTECTS = frozenset({"mist", "safeguard", "tailwind", "aqua_ring", "light_screen", "reflect"})
"""The auras that serve the one they stand over: worth taking off a seat against the computer (过河拆桥, 除雾), and
worth laying on a seat on its side."""


def environment_score(view: ObservationView, own, action: GameAction, beliefs) -> int | None:
    """What playing ``action`` is worth: an environment card, or one of the four tricks of the pack (高速旋转, 除雾,
    治愈铃声, 替身); None for any other card.  A value that is not positive keeps the card (``DECLINED`` where it is not
    worth playing here)."""
    head, kind_id = action.action_id.split(":", 2)[:2]
    if head != "play" or kind_id not in _PLAYS:
        return None
    if beliefs is None:
        beliefs = simple_beliefs(view)
    kind = CARD_KIND_BY_ID[kind_id]
    if kind.category is CardCategory.ENVIRONMENT:
        if kind.subtype in ("weather", "terrain"):
            return _standing(view, own, kind_id, beliefs)
        target = next((player for player in view.players if player.player_id == action.intent.target_ids[0]), None)
        if target is None:
            return None
        return _local(view, own, kind_id, target, beliefs)
    if kind_id == "rapid_spin":
        return _spin(view, own, beliefs)
    if kind_id == "heal_bell":
        return _bell(view, own, action, beliefs)
    if kind_id == "substitute":
        return _substitute(view, own)
    return _defog(view, own, beliefs)


def _standing_over(*, target_id: str | None, subtype: str, view: ObservationView):
    """The environment over ``target_id`` (None: the whole table) in the slot of the subtype, as the view tells it."""
    return next((item for item in view.environments
                 if item.target_id == target_id and item.slot == (subtype if target_id is None else f"{target_id}.{subtype}")),
                None)


def _side(view: ObservationView, own, player_id: str | None, beliefs) -> float:
    """How likely the seat is on the computer's side (1 for the computer itself, 1 where there is no setter to ask of)."""
    if player_id is None:
        return 1.0
    seat = next((player for player in view.players if player.player_id == player_id), None)
    return 1.0 if seat is None else _team_probability(view, own, seat, beliefs)


def _standing(view: ObservationView, own, kind_id: str, beliefs) -> int:
    """A weather or a terrain: what it does for the computer itself, and nothing where what stands in the slot was set
    by a seat on its own side (it is not written over)."""
    subtype = CARD_KIND_BY_ID[kind_id].subtype
    standing = _standing_over(target_id=None, subtype=subtype, view=view)
    if standing is not None and _side(view, own, standing.setter_id, beliefs) >= 0.5:
        return DECLINED
    others = [player for player in view.players if player.alive and player.player_id != own.player_id]
    if kind_id == "sunny_day":
        # every damage is fire and its source draws: 藤甲 takes one more of every blow, on whichever side it is worn
        armoured = [player for player in view.players if player.alive and "tengjia" in _kinds(player.equipment_card_ids)]
        if any(_team_probability(view, own, player, beliefs) >= 0.5 for player in armoured):
            return DECLINED
        return 58 if armoured else 32
    if kind_id == "rain_dance":
        # every damage is thunder and its target draws: what the seats against it take is worth as much as what it takes
        return 26
    if kind_id == "sandstorm":
        vigour = [player.hp for player in others]
        if own.hp >= max(vigour, default=own.hp):
            # the computer is the strongest, or one of the strongest: the storm would take a vigour off it
            return DECLINED if own.hp > min(vigour, default=own.hp) else 14
        return 45
    if kind_id == "snowscape":
        # a hand above the fewest on the table is brought down to it at every end of a turn, or a vigour goes
        least = min((player.hand_count for player in others), default=own.hand_count)
        return 42 if own.hand_count <= least else 14 if own.hand_count == least + 1 else DECLINED
    if kind_id == "electric_terrain":
        return 45 if own.hand_count >= 3 else 16
    if kind_id == "grassy_terrain":
        return 45 if own.hp < own.max_hp else 20
    return 25 if kind_id == "psychic_terrain" else 30           # 精神场地, 薄雾场地: every seat the same way


def _local(view: ObservationView, own, kind_id: str, target, beliefs) -> int:
    """A hazard or an aura at ``target``."""
    subtype = CARD_KIND_BY_ID[kind_id].subtype
    with_me = _team_probability(view, own, target, beliefs)
    standing = _standing_over(target_id=target.player_id, subtype=subtype, view=view)
    if subtype == "hazard":
        if not is_against(view, own, target, beliefs):
            return DECLINED
        if kind_id == "spikes":
            base = 50 if not target.equipment_card_ids else 20
        elif kind_id == "stealth_rock":
            if len(target.equipment_card_ids) < 2:
                return DECLINED
            base = 60
        elif kind_id == "toxic_spikes":
            base = 55 if target.hand_count >= target.hp else 30      # a vigour, not a card, where it triggers
        else:
            base = 40                                   # 黏黏网
        return _harm_score(view, own, target, beliefs, base)
    # an aura
    if with_me >= 0.5:
        if standing is not None:
            return DECLINED                              # it has one that stands: not written over
        if kind_id == "haze":
            return DECLINED
        if kind_id == "tailwind":
            # a 杀 more each play phase: worth while the seat holds more than one, or draws for them
            kills = len([card_id for card_id in (target.own_hand_card_ids or ()) if _kinds((card_id,)) & SHA_KINDS])
            return round((36 if kills >= 2 else 20) * with_me)
        if kind_id == "aqua_ring":
            return round((36 if target.hp < target.max_hp else 14) * with_me)
        return round((30 if kind_id == "mist" else 25) * with_me)     # 白雾, 神秘守护, 光墙, 反射壁
    if kind_id != "haze":
        return DECLINED                                  # what serves a seat against the computer
    return _harm_score(view, own, target, beliefs, 28, extra=6 * len(target.skills))


def _defog(view: ObservationView, own, beliefs) -> int:
    """除雾: what it would take off, and of whom -- a weather or a terrain a seat against the computer set, the
    hazards over the computer and over the seats with it within its reach; against that, what it would take off the
    seats against it: the hazards over them, and the auras that serve them."""
    worth = 0
    for subtype in ("weather", "terrain"):
        standing = _standing_over(target_id=None, subtype=subtype, view=view)
        if standing is not None:
            worth += 45 if _side(view, own, standing.setter_id, beliefs) < 0.5 else -25
    for player in view.players:
        if not player.alive or _distance_to(view, player.player_id) is None or _distance_to(view, player.player_id) > 1:
            continue
        with_me = _team_probability(view, own, player, beliefs)
        hazard = _standing_over(target_id=player.player_id, subtype="hazard", view=view)
        aura = _standing_over(target_id=player.player_id, subtype="aura", view=view)
        if with_me >= 0.5:
            if hazard is not None and hazard.kind_id in _HURTS_THE_HOLDER and hazard.remaining > 0:
                worth += 45
            if aura is not None and aura.kind_id in _PROTECTS:
                worth -= 30
        else:
            if hazard is not None and hazard.kind_id in _HURTS_THE_HOLDER and hazard.remaining > 0:
                worth -= 30
            if aura is not None and aura.kind_id in _PROTECTS:
                worth += 30
    return worth if worth > 0 else DECLINED


def _spin(view: ObservationView, own, beliefs) -> int:
    """高速旋转: the hazard over the computer goes -- worth a blow it would have taken --, and a seat within the
    distance of one against it takes one damage."""
    hazard = _standing_over(target_id=own.player_id, subtype="hazard", view=view)
    if hazard is None:
        return DECLINED
    near = [player for player in view.players if player.alive and player.player_id != own.player_id
            and _distance_to(view, player.player_id) == 1 and is_against(view, own, player, beliefs)]
    return 55 + (15 if hazard.kind_id in _HURTS_THE_HOLDER and hazard.remaining > 0 else 0) + (16 if near else 0)


def _bell(view: ObservationView, own, action: GameAction, beliefs) -> int:
    """治愈铃声: at a seat on the computer's side -- the hazard over it, and the delayed tricks lying in its judgement
    area; at a seat against it the trick would only do good."""
    target = next((player for player in view.players if player.player_id == action.intent.target_ids[0]), None)
    if target is None:
        return DECLINED
    with_me = _team_probability(view, own, target, beliefs)
    if with_me < 0.5:
        return DECLINED
    hazard = _standing_over(target_id=target.player_id, subtype="hazard", view=view)
    worth = (50 if hazard is not None and hazard.kind_id in _HURTS_THE_HOLDER and hazard.remaining > 0 else 0)
    worth += 40 if target.judgment_card_ids else 0
    return round(worth * with_me) if worth else DECLINED


def _substitute(view: ObservationView, own) -> int:
    """替身: a vigour and the card for a blow cancelled and the tricks that name the computer alone kept off -- not at
    two vigour left (the loss is paid first), worth more while the computer is whole."""
    if own.hp <= 2:
        return DECLINED
    return 36 + (8 if own.hp >= own.max_hp else 0)


# -- the prompts of the environments -----------------------------------------------------------------------------------


def environment_answer(view: ObservationView, request: DecisionRequest,
                       beliefs: dict[str, dict[str, float]] | None = None) -> tuple[str, str] | None:
    """How the computer answers the prompt of an environment; None where the kind is not one of theirs."""
    rule = _ANSWERS.get(request.kind)
    if rule is None:
        return None
    return rule(view, request, beliefs if beliefs is not None else simple_beliefs(view))


def _by_kept(view: ObservationView, own, options, beliefs) -> list:
    return sorted((option for option in options if option.category == "discard"),
                  key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))


def _least_kept(view: ObservationView, request, beliefs) -> tuple[str, str] | None:
    own = _own(view)
    cards = _by_kept(view, own, request.options, beliefs)
    return (cards[0].choice_id, "the_card_worth_least_kept") if cards else None


def _n_least_kept(view: ObservationView, request, beliefs) -> tuple[tuple[str, ...], str] | None:
    """As many cards as the question takes, those worth the least kept."""
    own = _own(view)
    cards = _by_kept(view, own, request.options, beliefs)
    if len(cards) < request.min_choices:
        return None
    return tuple(option.choice_id for option in cards[:request.min_choices]), "the_cards_worth_least_kept"


def _snow(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """雪景, the way (the 段's first place; ``engine/environment.py`` says in its context how many cards the hand is
    above the fewest on the table): the hand is brought down where what is thrown away is worth less than a vigour
    (``HEAL``, and ``LIFE`` more at two vigour left); else a vigour goes.  The last vigour is never given."""
    own = _own(view)
    if own.hp <= 1:
        return "adjust", "never_the_last_vigour"
    extra = int(dict(request.context).get("extra") or 0)
    worth = sum(sorted(kept_here(view, own, card_id, beliefs) for card_id in (own.own_hand_card_ids or ()))[:extra])
    if worth >= HEAL + (LIFE if own.hp <= 2 else 0):
        return "lose", "what_is_thrown_away_is_worth_more_than_a_vigour"
    return "adjust", "the_hand_is_worth_less_than_a_vigour"


def _aqua_ring(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str | tuple[str, str], str]:
    """水流环: two cards for a vigour -- the two worth the least kept, where together they are worth less than a
    vigour is; at two vigour left the vigour is worth more still; else the ring is not used."""
    own = _own(view)
    cards = _by_kept(view, own, request.options, beliefs)
    if len(cards) < 2:
        passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
        return (passing, "nothing_to_throw_away") if passing else ("pass", "the_only_way")
    worth = sum(kept_here(view, own, option.value, beliefs) for option in cards[:2])
    if own.hp > 2 and worth < HEAL:
        return (cards[0].choice_id, cards[1].choice_id), "two_cards_for_a_vigour"
    passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passing, "two_cards_are_worth_more_than_the_vigour") if passing else ("pass", "the_only_way")


def _spin_target(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """高速旋转's question: the blow goes at a seat within the distance of one that the computer may hurt -- the one
    least on its side; where there is none, nothing is dealt."""
    own = _own(view)
    by_id = {player.player_id: player for player in view.players}
    seats = [option for option in request.options if option.category == "target" and option.value in by_id
             and is_against(view, own, by_id[option.value], beliefs)]
    if not seats:
        passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
        return (passing, "nobody_to_hurt") if passing else ("pass", "the_only_way")
    first = min(seats, key=lambda option: (_team_probability(view, own, by_id[option.value], beliefs),
                                           by_id[option.value].hp, option.choice_id))
    return first.choice_id, "the_seat_within_reach"


def _grassy(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """青草场地: a vigour where it is hurt and has cards to spare, else a card."""
    own = _own(view)
    offered = {option.choice_id for option in request.options}
    if "heal" in offered and own.hp < own.max_hp and (own.hp <= 2 or own.hand_count >= own.hp):
        return "heal", "a_vigour_is_worth_more_than_a_card"
    return "draw", "a_card_not_seen"


def _stealth_rock(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """隐形岩: the piece of equipment worth the least kept where that is worth less than a vigour; else the vigour
    goes, never the last one."""
    own = _own(view)
    cards = _by_kept(view, own, request.options, beliefs)
    if not cards:
        return "lose", "nothing_to_throw_away"          # the free equipment has nothing left that may be thrown
    if own.hp <= 1 or kept_here(view, own, cards[0].value, beliefs) < (HEAL + (LIFE if own.hp <= 2 else 0)):
        return cards[0].choice_id, "the_equipment_worth_least_kept"
    passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passing, "a_piece_of_equipment_is_worth_more_than_a_vigour") if passing else (cards[0].choice_id, "the_only_way")


def _mist(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """白雾: the move is called off where the card that would leave is worth keeping (what it is worth kept here is
    a card not seen or more -- a 桃, a 闪, a 无懈可击, a piece of equipment); a card worth less than that goes, and
    the once a turn is kept for another."""
    own = _own(view)
    card_id = dict(request.context).get("card_id")
    if isinstance(card_id, str) and kept_here(view, own, card_id, beliefs) >= FRESH:
        return "cancel", "a_card_worth_keeping"
    passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passing, "a_card_worth_less_than_the_once_a_turn") if passing else ("cancel", "the_only_way")


def _safeguard(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """神秘守护: a 乐不思蜀 (``indulgence``) is thrown out; a 闪电 (``lightning``) only where three vigour gone would
    be the seat's last ones -- the trick is read off what the request says it is judged as (``kind`` of its context),
    never off the sentence."""
    own = _own(view)
    trick = dict(request.context).get("kind")
    if trick == "indulgence" or own.hp <= 3:
        return "clear", "the_delayed_trick_thrown_out"
    passing = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passing, "a_lightning_rarely_strikes") if passing else ("clear", "the_only_way")


def environment_taken_first(view: ObservationView, request: DecisionRequest,
                            beliefs: dict[str, dict[str, float]] | None) -> tuple[str, str] | None:
    """过河拆桥 asks which card of the area it named (``dismantle_visible_card``) and the cards are environments of the
    seat's area: a hazard off a seat on the computer's side, the aura that protects off one against it -- what
    ``_dismantle_area`` chose the area for --; among those worth the same, the first.  None where the request names no
    seat or no card of it is an environment's: the computer's own rule for a card it can see chooses then."""
    target = next((player for player in view.players
                   if player.player_id == dict(request.context).get("target_id")), None)
    cards = [option for option in request.options
             if (definition := _visible_definition(option.value)) is not None and definition.kind_id in ENVIRONMENT_KINDS]
    if target is None or not cards:
        return None
    wanted = _HURTS_THE_HOLDER if _team_probability(view, _own(view), target, beliefs) >= 0.5 else _PROTECTS
    first = min(cards, key=lambda option: (_visible_definition(option.value).kind_id not in wanted, option.choice_id))
    return first.choice_id, "the_environment_worth_taking_first"


def _dismantle_area(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """过河拆桥 at a seat whose area holds an environment: a hazard comes off a seat on the computer's side, an aura
    that protects off a seat against it; else what the other areas are worth is ``ai.area_worth_most``'s to say."""
    offered = {option.category: option.choice_id for option in request.options}
    if "environment" not in offered:
        return None
    target = next((player for player in view.players if player.player_id == dict(request.context).get("target_id")), None)
    if target is None:
        return None
    own = _own(view)
    hazard = _standing_over(target_id=target.player_id, subtype="hazard", view=view)
    aura = _standing_over(target_id=target.player_id, subtype="aura", view=view)
    if _team_probability(view, own, target, beliefs) >= 0.5:
        if hazard is not None:
            return offered["environment"], "the_hazard_off_a_seat_on_the_side"
        return None
    if aura is not None and (aura.kind_id in _PROTECTS or not {"equipment", "hand", "judgment"} & set(offered)):
        return offered["environment"], "the_aura_off_a_seat_against_it"
    return None


_ANSWERS = {
    "environment_grassy": _grassy,
    "environment_stealth_rock": _stealth_rock,
    "environment_mist": _mist,
    "environment_safeguard": _safeguard,
    "environment_snow": _snow,
    "environment_snow:cards": lambda view, request, beliefs: _n_least_kept(view, request, beliefs) or ("adjust", "nothing_to_throw_away"),
    "environment_aqua_ring": _aqua_ring,
    "environment_spin": _spin_target,
    "dismantle_area": _dismantle_area,
}
