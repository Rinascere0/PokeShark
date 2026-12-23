"""What the computer thinks of the environments (the pack 万象天境, ``engine/environment.py``): what it is worth to
set one, and how the prompts of the environments are answered.  One rule for the three difficulties: they differ in
what they believe of the seats they cannot see, not in the rule.

A game without the pack never asks anything here, so neither corpus changes by this module.  The worths are a first
ruling from the cards' texts (2026-12-23): a weather and a terrain take every seat the same way, so they are worth
what they do for the computer itself (求雨 while its hand is the least, 沙暴 while it is not the strongest, 雪景 while
it is the weakest and hurt); a hazard is worth what a blow at the seat is (``ai_cards._harm_score``), by what the
hazard finds there; an aura is worth what it keeps off a seat on the computer's side, and 黑雾 is worth a blow at a
seat against it that has skills to raise or lower a damage.  The arena says in time which of these is wrong
(``docs/plans/AI_OPTIMIZATION.md``): no league was run for this module yet."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID, CardCategory
from pokeshark.engine.actions import DecisionRequest, GameAction
from pokeshark.engine.ai_beliefs import _team_probability, is_against, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, _harm_score, _own
from pokeshark.engine.ai_answers import LIFE          # here lazily, as this module is: ai_answers is loaded first
from pokeshark.engine.ai_skills import FRESH, HEAL, kept_here
from pokeshark.engine.ai_view import _visible_definition
from pokeshark.engine.environment import ENVIRONMENT_KINDS
from pokeshark.engine.observation import ObservationView

_PLAYS = frozenset(ENVIRONMENT_KINDS) | {"rapid_spin", "defog"}
"""The kinds whose play is worth what ``environment_score`` says."""
_HURTS_THE_HOLDER = frozenset({"spikes", "stealth_rock", "toxic_spikes", "sticky_web", "sandstorm"})
"""What is worth taking off a seat on the computer's side (过河拆桥, 清除浓雾)."""
_PROTECTS = frozenset({"mist", "safeguard", "heal_bell"})
"""What is worth taking off a seat against the computer."""


def environment_score(view: ObservationView, own, action: GameAction, beliefs) -> int | None:
    """What playing ``action`` is worth: an environment card, 高速旋转 or 清除浓雾; None for any other card.  A value
    that is not positive keeps the card (``DECLINED`` where it is not worth playing here)."""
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
        return 70 if _standing_over(target_id=own.player_id, subtype="hazard", view=view) else DECLINED
    return _defog(view, own, action, beliefs)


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
        return 45 if own.hp < own.max_hp and own.hand_count > own.hp else 14
    if kind_id == "rain_dance":
        least = min((player.hand_count for player in others), default=own.hand_count)
        return 55 if own.hand_count <= least else 30 if own.hand_count <= least + 1 else 10
    if kind_id == "sandstorm":
        vigour = [player.hp for player in others]
        if own.hp >= max(vigour, default=own.hp):
            # the computer is the strongest, or one of the strongest: the storm would take a vigour off it
            return DECLINED if own.hp > min(vigour, default=own.hp) else 14
        return 45
    if kind_id == "snowscape":
        hurt = own.hp < own.max_hp and own.armour == 0
        return 55 if hurt and own.hp <= min((player.hp for player in others), default=own.hp) else 12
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
            base = 50 if target.hand_count >= target.hp else 25
        else:
            base = 40                                   # 黏黏网
        return _harm_score(view, own, target, beliefs, base)
    # an aura
    if with_me >= 0.5:
        if standing is not None:
            return DECLINED                              # it has one that stands: not written over
        if kind_id == "haze":
            return DECLINED
        if kind_id == "heal_bell":
            return round((60 if _standing_over(target_id=target.player_id, subtype="hazard", view=view) else 15) * with_me)
        return round((30 if kind_id == "mist" else 25) * with_me)
    if kind_id != "haze":
        return DECLINED                                  # what protects a seat against the computer
    return _harm_score(view, own, target, beliefs, 28, extra=6 * len(target.skills))


def _defog(view: ObservationView, own, action: GameAction, beliefs) -> int:
    """清除浓雾: the terrain a seat against the computer set, or the local environments of a seat -- a hazard off one on
    its own side, an aura off one against it."""
    if not action.intent.target_ids:
        terrain = _standing_over(target_id=None, subtype="terrain", view=view)
        if terrain is None:
            return DECLINED
        with_me = _side(view, own, terrain.setter_id, beliefs)
        return DECLINED if with_me >= 0.5 else 45
    target = next((player for player in view.players if player.player_id == action.intent.target_ids[0]), None)
    if target is None:
        return DECLINED
    hazard = _standing_over(target_id=target.player_id, subtype="hazard", view=view)
    aura = _standing_over(target_id=target.player_id, subtype="aura", view=view)
    if _team_probability(view, own, target, beliefs) >= 0.5:
        return 45 if hazard is not None and hazard.kind_id in _HURTS_THE_HOLDER else DECLINED
    if aura is None:
        return DECLINED
    return _harm_score(view, own, target, beliefs, 30 if aura.kind_id in _PROTECTS else 12)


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


def _sunny(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """大晴天: a vigour is worth more than any card of the hand; the card worth the least kept is thrown away.
    大地 (the pack L00) offers the same vigour for no card where another 丰缘 seat leads the table: it is taken
    first (``engine.environment.py`` names the option ``dadi``)."""
    if any(option.choice_id == "dadi" for option in request.options):
        return "dadi", "the_vigour_for_no_card"
    return _least_kept(view, request, beliefs) or ("pass", "nothing_to_throw_away")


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
    "environment_sunny": _sunny,
    "environment_grassy": _grassy,
    "environment_stealth_rock": _stealth_rock,
    "environment_toxic": lambda view, request, beliefs: _least_kept(view, request, beliefs) or ("pass", "nothing_to_throw_away"),
    "environment_mist": _mist,
    "environment_safeguard": _safeguard,
    "dismantle_area": _dismantle_area,
}
