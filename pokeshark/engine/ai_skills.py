"""What the skills of the twenty-five standard heroes are worth to the computer, and how it answers their questions.

The skills of the wild kingdom say themselves what they are worth (``ai_value``, by ``ai_want``); those of the standard
heroes are the turn engine's own and said nothing until 2026-12-16 -- most of them were never taken.  Their value is
here: by what the skill does, by whom it names, by what the computer gives up for it (a card spent as something else is
worth what it would have been worth kept) and by what it believes of the seats it cannot see.  Every difficulty takes
these values as the base of a skill's action, as it takes ``ai_cards.card_score`` for a card.

``skill_option`` is the rules of the questions those skills ask: which cards to give away, to throw away or to
exchange, who is to begin the duel of 离间, in which order 观星 puts the cards it saw, and the triggers that are always
worth setting off.
"""

from __future__ import annotations

from math import comb

from pokeshark.data.cards import CARD_KIND_BY_ID, CardCategory, is_kill_kind
from pokeshark.engine.actions import DecisionRequest, GameAction
from pokeshark.engine.ai_beliefs import _team_probability, is_against, simple_beliefs
from pokeshark.engine.ai_cards import (
    DECLINED,
    NEVER,
    _HORSES_MINUS,
    _KILL_IN_HAND,
    _WEAPON_RANGE,
    _danger,
    _equipment_worth,
    _harm_score,
    _kinds,
    _missing,
    _own,
    _seat_value,
    _side,
    _spoil_score,
    kill_value,
    worth_taking,
)
from pokeshark.engine.ai_view import _visible_definition, call_may_be_answered
from pokeshark.engine.observation import ObservedPlayer, ObservationView
from pokeshark.engine.skills import SKILLS

SPARE = 4.5
"""What a card may be worth kept at most to be given away or exchanged for one not seen yet: a 借刀杀人, a 闪电, a
桃园结义, a second 杀, an equipment the computer already wears a better one of."""

FRESH = 6
"""What a card not yet seen is worth to whoever draws it -- a little over the average of the deck, for it may be one the
hand has none of: what 制衡 gives for a card."""

HEAL = 26
"""What one vigour brought back is worth, before the seat's wounds are looked at."""

KEJI_KEPT = 10
"""How many cards 吕蒙 keeps in his hand by 克己 (skipping the discard phase).  Beyond it the discard phase takes the
excess as it does for everyone: a hoard of thirty is cards the deck no longer gives anybody -- the 杀 and the 闪 of the
whole game in one hand -- and with a lord who names nobody the game never ends."""


def skill_score(view: ObservationView, action: GameAction, beliefs: dict[str, dict[str, float]] | None = None,
                actions: tuple[GameAction, ...] = ()) -> int | None:
    """What taking ``action`` in the computer's own play phase is worth, if it is a skill of a standard hero; None for
    anything else.  ``beliefs`` is what the computer holds of the seats it cannot see (``None``: the simple computer's).
    A value that is not positive means the skill is not used here."""
    intent = action.intent
    if not intent.skill_id or intent.skill_id in SKILLS:
        return None
    rule = _SKILLS.get(intent.skill_id.rsplit(".", 1)[-1])
    if rule is None:
        return 0
    own = _own(view)
    if beliefs is None:
        beliefs = simple_beliefs(view)
    targets = [next(player for player in view.players if player.player_id == named) for named in intent.target_ids]
    return rule(view, own, action, targets, beliefs, actions)


def kept_here(view: ObservationView, own: ObservedPlayer, card_id: str, beliefs) -> float:
    """What keeping ``card_id`` is worth to the computer here.  A card it wears is worth what that piece does on the
    table (``ai_cards._equipment_worth``): 制衡 may give it up, and so may 武圣, 急救 and the 贯石斧 -- until
    2026-12-16 it was worth what the same equipment is worth spare in the hand (2), and the computer paid the 贯石斧
    with its 八卦阵 before a second 杀 (#30).  A card of the hand is worth by its kind (``ai_cards.KEPT_WORTH``) --
    more where it is the last of what keeps the computer alive (a 闪 with no 八卦阵 to judge for it, a 桃), less where
    the computer holds another that does the same (a second 杀 with neither a 诸葛连弩 nor 咆哮, an equipment the
    computer already wears one at least as good of)."""
    definition = _visible_definition(card_id)
    if definition is None:
        return 0.0
    kind_id = definition.kind_id
    if card_id in own.equipment_card_ids:
        return _equipment_worth(view, own, kind_id, beliefs)
    worth = worth_taking(card_id)
    hand = tuple(card for card in own.own_hand_card_ids or () if (other := _visible_definition(card)) and other.kind_id == kind_id)
    worn = _kinds(own.equipment_card_ids)
    if kind_id == "shan" and len(hand) == 1 and "bagua_formation" not in worn:
        return worth + 10
    if kind_id == "tao" and len(hand) == 1:
        return worth + 10
    if is_kill_kind(kind_id) and len(hand) > 1 and "crossbow" not in worn and "paoxiao" not in own.skills:
        return 3                                   # 咆哮 (张飞) lets him play as many as he holds
    if definition.category is CardCategory.EQUIPMENT:
        # worse than what the computer wears in its slot -- the same kind, or one worth no more there
        slot = CARD_KIND_BY_ID[kind_id].subtype or kind_id
        same = [worn_kind for worn_kind in worn if (CARD_KIND_BY_ID[worn_kind].subtype or worn_kind) == slot]
        if any(_equipment_worth(view, own, worn_kind, beliefs) >= _equipment_worth(view, own, kind_id, beliefs)
               for worn_kind in same):
            return 2
    return worth


def _spent(action: GameAction) -> tuple[str, ...]:
    """The cards a skill's action spends: what the engine names in ``cost_card_ids``, or the one it names as the
    card of the action."""
    intent = action.intent
    if intent.cost_card_ids:
        return tuple(intent.cost_card_ids)
    return (intent.card_id,) if intent.card_id else ()


def _kind(card_id: str) -> str | None:
    definition = _visible_definition(card_id)
    return definition.kind_id if definition else None


def _keeps_reach(card_id: str) -> bool:
    """Whether throwing the card away leaves the seat's attack range as it is: it is not its weapon nor its −1 马."""
    kind_id = _kind(card_id)
    if kind_id is None:
        return True
    return kind_id not in _HORSES_MINUS and CARD_KIND_BY_ID[kind_id].subtype != "weapon"


def _colour_of(card_id: str) -> str | None:
    definition = _visible_definition(card_id)
    if definition is None:
        return None
    return "black" if definition.suit.value in {"spades", "clubs"} else "red"


def _cheapest(view, own, cards, beliefs, count: int) -> list[str]:
    """``count`` cards of ``cards``, those worth the least kept first."""
    return sorted(cards, key=lambda card: (kept_here(view, own, card, beliefs), card))[:max(0, count)]


def _less_kept(value: int, paid: float) -> int:
    """A value less what the cards spent would have been worth kept; not worth it where nothing is left of the value."""
    return DECLINED if value <= paid else value - round(paid)


# -- a card of the hand as another card ------------------------------------------------------------------------------


def _lent_kill(view, own, action, targets, beliefs, actions) -> int:
    """武圣 (a red card), 龙胆 (a 闪) and 丈八蛇矛 (two cards): what a 杀 is worth at the seat -- of the colour of the
    card, so that black at a 仁王盾 is never spent, and two cards of different colours are none -- less what the cards
    would have been worth kept."""
    cards = _spent(action)
    colours = {_colour_of(card) for card in cards}
    value = kill_value(view, own, targets[0], beliefs, colours.pop() if len(colours) == 1 else None)
    if value <= DECLINED:
        return value
    return _less_kept(value, sum(kept_here(view, own, card, beliefs) for card in cards))


def _qixi(view, own, action, targets, beliefs, actions) -> int:
    """奇袭: a black card as a 过河拆桥 at the seat -- what the card broken or taken there is worth, less the card."""
    value = _spoil_score(view, own, targets[0], beliefs, 44, action, actions)
    if value <= DECLINED:
        return value
    return _less_kept(value, kept_here(view, own, _spent(action)[0], beliefs))


def _guose(view, own, action, targets, beliefs, actions) -> int:
    """国色: a diamond as a 乐不思蜀 on the seat -- what skipping its turn is worth, less the card."""
    value = _harm_score(view, own, targets[0], beliefs, 56, extra=_danger(targets[0]))
    if value is None:
        return DECLINED
    return _less_kept(value, kept_here(view, own, _spent(action)[0], beliefs))


def _jijiang(view, own, action, targets, beliefs, actions) -> int:
    """激将: the lord's call for a 杀 -- worth a 杀 where a hero of 蜀 could answer it, nothing where none could."""
    target = targets[0]
    if not call_may_be_answered(view, "jijiang"):
        return NEVER
    if not is_against(view, own, target, beliefs):
        return DECLINED
    return 74 + (target.max_hp - target.hp)


# -- what a skill does with cards of its own ------------------------------------------------------------------------


def _rende(view, own, action, targets, beliefs, actions) -> int:
    """仁德: cards of the hand to a seat on the computer's side.  Two of them bring back a vigour once in a turn, so
    where the computer is wounded two cards it can spare are given for that; where the hand is over what may be kept,
    what the end of the turn would take is given instead of thrown away."""
    target = targets[0]
    if _side(view, own, target, beliefs) < 0.5:
        return DECLINED
    spare = [card for card in own.own_hand_card_ids or () if kept_here(view, own, card, beliefs) <= SPARE]
    if _missing(own) and len(spare) >= 2:
        return 30 + 5 * _missing(own)
    over = own.hand_count - own.hp
    if over > 0 and spare:
        return 4 * min(over, len(spare))
    return DECLINED


def _exchange_worth(view, own, card_id, beliefs) -> float:
    """What a card 制衡 may exchange is worth where it lies (``kept_here`` says of both places)."""
    return kept_here(view, own, card_id, beliefs)


def _spare_for_exchange(view, own, beliefs) -> list[str]:
    """The cards worth less than one not seen yet, those worth the least first: what 制衡 gives."""
    worth = {card: _exchange_worth(view, own, card, beliefs) for card in (*(own.own_hand_card_ids or ()), *own.equipment_card_ids)}
    return sorted((card for card, value in worth.items() if value < FRESH), key=lambda card: (worth[card], card))


def _zhiheng(view, own, action, targets, beliefs, actions) -> int:
    """制衡: what is given up for as many cards not seen -- only where there is a card worth less than one of those."""
    spare = _spare_for_exchange(view, own, beliefs)
    if not spare:
        return DECLINED
    # every card of the spare set is worth less than FRESH (``_spare_for_exchange``), so the difference is positive
    return round(FRESH * len(spare) - sum(_exchange_worth(view, own, card, beliefs) for card in spare))


def _heal_worth(view, own, target, beliefs) -> float:
    """What bringing the seat one vigour back is worth: nothing where it is not wounded, or where the seat is not
    more likely on the computer's side than against it (one believed half and half is not healed: until #31 the lord
    brought back the vigour of a seat that was as likely the turncoat as his loyalist)."""
    with_me = _side(view, own, target, beliefs)
    if with_me <= 0.5 or target.hp >= target.max_hp:
        return 0.0
    return (HEAL + 6 * min(3, _missing(target))) * with_me


def _qingnang(view, own, action, targets, beliefs, actions) -> int:
    """青囊: a card of the hand for one vigour of a wounded seat on the computer's side."""
    value = _heal_worth(view, own, targets[0], beliefs)
    hand = own.own_hand_card_ids or ()
    if not value or not hand:
        return DECLINED
    return _less_kept(round(value), kept_here(view, own, _cheapest(view, own, hand, beliefs, 1)[0], beliefs))


def _jieyin(view, own, action, targets, beliefs, actions) -> int:
    """结姻: two cards of the hand for one vigour of the computer and one of a wounded male seat -- worth it where the
    seat is on the computer's side, and the more where the computer is wounded too (a seat against it would be healed
    as well: not then)."""
    if _side(view, own, targets[0], beliefs) < 0.5 or targets[0].hp >= targets[0].max_hp:
        return DECLINED
    value = _heal_worth(view, own, own, beliefs) + _heal_worth(view, own, targets[0], beliefs)
    if not value or own.hand_count < 2:
        return DECLINED
    paid = sum(kept_here(view, own, card, beliefs) for card in _cheapest(view, own, own.own_hand_card_ids or (), beliefs, 2))
    return DECLINED if value <= paid else round(value - paid)


def _kurou(view, own, action, targets, beliefs, actions) -> int:
    """苦肉: one vigour for two cards.  Only while there is vigour to give: not below three left."""
    if own.hp < 4:
        return DECLINED
    return 24 + 4 * max(0, 3 - own.hand_count)


_ODDS: dict[tuple[int, int], float] = {}


def _more_kills(hand_first: int, hand_second: int) -> float:
    """How likely a seat with ``hand_first`` cards holds more 杀 than one with ``hand_second`` (neither hand is seen: a
    card is a 杀 in the share of the deck that ``_KILL_IN_HAND`` names).  The seat that has to play 杀 first -- the one that begins a duel -- loses when it has
    no more of them than the other."""
    key = (hand_first, hand_second)
    if key not in _ODDS:
        first = [comb(hand_first, drawn) * _KILL_IN_HAND ** drawn * (1 - _KILL_IN_HAND) ** (hand_first - drawn)
                 for drawn in range(hand_first + 1)]
        second = [comb(hand_second, drawn) * _KILL_IN_HAND ** drawn * (1 - _KILL_IN_HAND) ** (hand_second - drawn)
                  for drawn in range(hand_second + 1)]
        _ODDS[key] = sum(first[one] * second[other]
                         for one in range(len(first)) for other in range(len(second)) if one > other)
    return _ODDS[key]


def _duel_value(view, own, first: ObservedPlayer, second: ObservedPlayer, beliefs) -> float:
    """A duel that ``first`` begins with ``second``, neither being the computer: by how likely each is to win and how
    much the damage is worth where it lands -- for the computer, against a seat that is not on its side."""
    first_wins = _more_kills(first.hand_count, second.hand_count)
    against = {player: (1 - 2 * _side(view, own, player, beliefs)) * (40 + _seat_value(player)) for player in (first, second)}
    # where both are on the computer's side the value is negative and the skill is not used (``_less_kept``)
    return first_wins * against[second] + (1 - first_wins) * against[first]


def _lijian(view, own, action, targets, beliefs, actions) -> int:
    """离间: a card of the hand or of the equipment to make two other male seats duel.  Worth the damage expected where
    it lands, with the seat that is the more likely to win set against the other one, less the card: nothing where
    either seat is not against the computer.  Both take their chance of the wound, so one of them is never a seat on
    the computer's side, nor the lord to a loyalist or a turncoat (until 2026-12-29 only two friends made the skill
    DECLINED, and a loyalist set the lord on a rebel five times in four hundred games)."""
    first, second = targets
    if any(not is_against(view, own, seat, beliefs) for seat in targets):
        return DECLINED
    value = max(_duel_value(view, own, one, other, beliefs) for one, other in ((first, second), (second, first)))
    return _less_kept(round(value), kept_here(view, own, _spent(action)[0], beliefs))


def _fanjian(view, own, action, targets, beliefs, actions) -> int:
    """反间: the seat guesses the suit of a card of the hand shown to it at random -- three guesses in four are wrong
    and it takes a damage; it keeps the card.  A 杀's worth at the seat by those odds, less the card it keeps: at
    least 2, so it is used wherever the seat is not on the computer's side (``_harm_score`` says None there)."""
    value = _harm_score(view, own, targets[0], beliefs, 40, damage=True, lethal=targets[0].hp <= 1)
    if value is None:
        return DECLINED
    return round(value * 0.75) - 8


_SKILLS = {
    "wusheng": _lent_kill, "longdan": _lent_kill, "serpent_spear": _lent_kill,
    "qixi": _qixi, "guose": _guose, "jijiang": _jijiang,
    "rende": _rende, "zhiheng": _zhiheng, "qingnang": _qingnang, "jieyin": _jieyin, "kurou": _kurou,
    "lijian": _lijian, "fanjian": _fanjian,
}
"""The skills of the standard heroes that are an action in the computer's own play phase, by name."""


# -- the questions the skills ask ------------------------------------------------------------------------------------


def _yes(request: DecisionRequest) -> tuple[str, str] | None:
    """The option that sets the skill off (刚烈's is of the category ``trigger``, every other one's of ``yes``)."""
    option = next((option for option in request.options if option.category in {"yes", "trigger"}), None)
    return (option.choice_id, "the_trigger_costs_nothing") if option else None


def _passing(request: DecisionRequest, reason: str) -> tuple[str, str] | None:
    option = next((option for option in request.options if option.category == "pass"), None)
    return (option.choice_id, reason) if option else None


def _guanxing_plan(view: ObservationView, beliefs, pool) -> tuple[list[str], list[str]]:
    """观星: the cards seen, by the seat each is to go to.  The computer draws first, then every living seat in the
    order of the turn, two each (as far as the computer knows).  A card goes where it is worth most: the best to the
    computer and to the seats on its side, the worst to those against it.  What no seat draws is left for the bottom."""
    own = _own(view)
    alive = sorted((player for player in view.players if player.alive), key=lambda player: player.seat_index)
    at = next(index for index, player in enumerate(alive) if player.player_id == own.player_id)   # the computer is alive: it decides
    left, top = list(pool), []
    for drawer in (player for player in alive[at:] + alive[:at] for _ in (0, 1)):
        if not left:
            break
        with_me = 1.0 if drawer.player_id == own.player_id else _team_probability(view, own, drawer, beliefs)
        weight = 1.0 if drawer.player_id == own.player_id else 0.8 * (2 * with_me - 1)
        pick = max(left, key=lambda card: (worth_taking(card) * weight, -left.index(card)))
        top.append(pick)
        left.remove(pick)
    return top, left


def _guanxing_next(view, request: DecisionRequest, beliefs) -> str | None:
    """观星 asks, card by card, which one is to lie on the draw pile next (``top:``), then says when to stop; the rest
    is put to the bottom, card by card too (``bottom:``).  The plan (``_guanxing_plan``) is followed in its order."""
    context = dict(request.context)
    top, bottom = _guanxing_plan(view, beliefs, tuple(context.get("pool") or ()))
    wanted = top if request.kind == "guanxing_order" else bottom + top
    offered = {option.value: option.choice_id for option in request.options if option.category in {"top", "bottom"}}
    following = next((offered[card] for card in wanted if card in offered), None)
    if following is not None:
        return following
    return "done" if request.kind == "guanxing_order" else None


def _rende_cards(view, own, offered: dict[str, str], beliefs) -> tuple[str | tuple[str, ...], str]:
    """仁德 asks which cards to give (``offered``: the card by the id of its option): the two worth the least kept
    where a vigour is to be had for them, else what the end of the turn would take, else one."""
    hand = tuple(card for card in own.own_hand_card_ids or () if card in offered)
    spare = [card for card in _cheapest(view, own, hand, beliefs, len(hand)) if kept_here(view, own, card, beliefs) <= SPARE]
    over = own.hand_count - own.hp
    if _missing(own) and len(spare) >= 2:
        return _named(offered, spare[:2]), "two_spare_cards_for_a_vigour"
    if over > 0 and spare:
        return _named(offered, spare[:min(over, len(spare))]), "what_the_turn_would_take_goes_to_a_seat_on_my_side"
    return _named(offered, spare[:1] or _cheapest(view, own, hand, beliefs, 1)), "the_card_worth_least_kept"


def _named(offered: dict[str, str], cards) -> str | tuple[str, ...]:
    """The ids of the options of ``cards``; one card is one answer."""
    return offered[cards[0]] if len(cards) == 1 else tuple(offered[card] for card in cards)


def skill_option(view: ObservationView, request: DecisionRequest,
                 beliefs: dict[str, dict[str, float]] | None = None) -> tuple[str | tuple[str, ...], str] | None:
    """How the computer answers a question of a skill of a standard hero; None where the skill has no rule here (the
    other rules of the prompts apply)."""
    if request.kind in {"jizhi", "tiandu", "ganglie_trigger"}:
        return _yes(request)
    if request.kind in {"guanxing_order", "guanxing_bottom_order"}:
        following = _guanxing_next(view, request, beliefs or simple_beliefs(view))
        return (following, "by_the_plan_of_guanxing") if following else None
    own = _own(view)
    if beliefs is None:
        beliefs = simple_beliefs(view)
    kind = request.kind
    if kind == "keji":
        # 吕蒙 keeps what he drew while the hand is still one a turn can use (``KEJI_KEPT``); the rest goes back round
        if own.hand_count <= KEJI_KEPT:
            return _yes(request)
        return _passing(request, "the_hand_is_large_enough_to_discard")
    if kind == "zhiheng_cards":
        spare = [option.choice_id for option in request.options
                 if option.category == "discard" and _exchange_worth(view, own, option.value, beliefs) < FRESH]
        return (tuple(spare), "what_is_worth_less_than_a_card_not_seen") if spare else None
    if kind == "rende_cards":
        return _rende_cards(view, own, {option.value: option.choice_id for option in request.options
                                        if option.category == "give"}, beliefs)
    if kind in {"qingnang_cost", "jieyin_cost", "serpent_spear_cost"}:
        offered = [option for option in request.options if option.category == "discard"]
        count = request.min_choices
        chosen = [option.choice_id for option in sorted(offered, key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))][:count]
        return (chosen[0] if count == 1 else tuple(chosen), "the_cards_worth_least_kept") if len(chosen) == count else None
    if kind == "guicai":
        # the engine does not say whose judgement this is nor what it is for: a card is not spent on a guess
        return _passing(request, "the_judgement_is_not_seen")
    if kind == "tuxi":
        enemies = [player for player in view.players if player.alive and player.player_id != own.player_id
                   and player.hand_count > 0 and is_against(view, own, player, beliefs)]
        # a card taken from each of two seats against the computer is worth the two drawn; one taken where the seat
        # holds enough for it to miss
        enough = len(enemies) >= 2 or (enemies and max(player.hand_count for player in enemies) >= 3)
        return _yes(request) if enough else _passing(request, "the_cards_drawn_are_worth_more")
    if kind == "tuxi_targets":
        seats = {option.value: option for option in request.options if option.category == "target"}
        players = {player.player_id: player for player in view.players}
        order = sorted(seats, key=lambda seat: (-players[seat].hand_count, _side(view, own, players[seat], beliefs), seat))
        taken = [seats[seat].choice_id for seat in order if is_against(view, own, players[seat], beliefs)][:request.max_choices]
        if not taken:
            return None
        return (taken[0] if len(taken) == 1 else tuple(taken)), "the_seats_against_it_that_hold_the_most"
    if kind == "ganglie":
        # the judgement of 夏侯惇 was no heart: the computer gives a vigour or two cards -- the cards where they are
        # spare or it is down to one vigour, else the vigour
        cards = sorted((option for option in request.options if option.category == "discard"),
                       key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))
        damage = next((option.choice_id for option in request.options if option.category == "damage"), None)
        if len(cards) >= 2:
            paid = kept_here(view, own, cards[0].value, beliefs) + kept_here(view, own, cards[1].value, beliefs)
            if own.hp <= 1 or paid <= 2 * SPARE or (own.hp <= 2 and paid <= 14):
                return (cards[0].choice_id, cards[1].choice_id), "two_spare_cards_before_a_vigour"
        return (damage, "a_vigour_before_two_cards") if damage else None
    if kind == "liuli":
        # 流离: a card thrown away sends the 杀 on to another seat.  Worth it where a seat against the computer can be
        # reached without the card (it is not the weapon, nor a −1 马), for whatever card is worth the least kept: the
        # 杀 goes where it hurts the computer's side less than where it was aimed
        context = dict(request.context)
        distances = dict(view.distances_from_viewer)
        weapon = next((kind_id for kind_id in _kinds(own.equipment_card_ids)
                       if CARD_KIND_BY_ID[kind_id].subtype == "weapon"), None)
        reach = _WEAPON_RANGE[weapon] if weapon else 1     # what the engine's attack range is: the weapon's own reach
        spared = {own.player_id, context.get("source_id")}
        enemies = [player for player in view.players
                   if player.alive and player.player_id not in spared and distances.get(player.player_id, reach + 1) <= reach
                   and not ("kongcheng" in player.skills and not player.hand_count)
                   and is_against(view, own, player, beliefs)]
        cards = sorted((option for option in request.options if option.category == "discard" and _keeps_reach(option.value)),
                       key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))
        if enemies and cards:
            return cards[0].choice_id, "the_kill_goes_on_to_a_seat_against_the_computer"
        return _passing(request, "no_seat_against_the_computer_is_in_reach")
    if kind == "liuli_target":
        # of the seats the computer may hurt (``is_against``) the one that is the easier to hurt; where the engine
        # offers none (what is legal is decided by the card thrown away, which the view does not retrace), the one
        # least on the computer's side, the lord last of all -- until 2026-12-29 a seat believed a little on its side
        # came after him in that order, and a loyalist sent the 杀 on to his own lord
        seats = {option.value: option for option in request.options if option.category == "target"}
        players = {player.player_id: player for player in view.players}

        def order_of(seat: str):
            player = players[seat]
            if is_against(view, own, player, beliefs):
                return 0, -_seat_value(player), 0.0, seat
            return 1, 0, _side(view, own, player, beliefs), seat

        return seats[min(seats, key=order_of)].choice_id, "the_seat_against_the_computer_that_is_easiest_to_hurt"
    if kind == "lijian_initiator":
        seats = {option.value: option for option in request.options if option.category == "target"}
        players = {player.player_id: player for player in view.players}
        order = sorted(seats)
        best = max(order, key=lambda seat: (
            _duel_value(view, own, players[seat], players[next(other for other in order if other != seat)], beliefs)
            if len(order) > 1 else 0.0, -order.index(seat)))
        return seats[best].choice_id, "begins_who_puts_the_damage_where_the_computer_wants_it"
    return None


def lent_answer(view: ObservationView, request: DecisionRequest,
                beliefs: dict[str, dict[str, float]] | None = None) -> tuple[str, str] | None:
    """A 闪 or a 杀 is asked for (``flash``, ``duel_kill``) and the options name the cards of the hand that answer it,
    some lent their kind by a skill (龙胆 a 闪 as a 杀 or the other way round, 武圣 a red card as a 杀, 倾国 a black
    card as a 闪, 丈八蛇矛 two cards as a 杀).  The card that is what is asked for comes first -- until 2026-12-16 the last option of the kind
    was taken, a lent card before the real one; among those lent, the one that costs the least kept."""
    own = _own(view)
    if beliefs is None:
        beliefs = simple_beliefs(view)
    asked, prefix = ("shan", "flash:") if request.kind == "flash" else ("sha", "kill:")
    plain = next((option.choice_id for option in request.options if option.choice_id.startswith(prefix)), None)
    if plain is not None:
        return plain, f"prefer_{'flash' if asked == 'shan' else 'kill'}"

    def paid(choice_id: str) -> float | None:
        if choice_id.startswith(("longdan:", "wusheng:", "qingguo:")):
            cards = (choice_id.split(":", 1)[1],)
        elif choice_id == "serpent_spear":
            cards = tuple(_cheapest(view, own, own.own_hand_card_ids or (), beliefs, 2))
        else:
            return None
        if not cards:
            return None
        return sum(kept_here(view, own, card, beliefs) for card in cards)

    offered = [option for option in request.options if option.category in {"flash", "kill"}]
    lent = sorted((cost, option.choice_id) for option in offered if (cost := paid(option.choice_id)) is not None)
    if not lent:
        # what a skill of the wild kingdom lends is answered by what the card costs kept here (杂耍 an area card,
        # 技师 a swap, 猛攻 the top of the pile, which costs no card at all) -- until 2026-12-16 (#33) the last
        # such option was taken
        wild = sorted((_wild_lent_cost(view, own, option, beliefs), option.choice_id) for option in offered)
        if not wild:
            return None
        cost, choice_id = wild[0]
        if cost > 2 * SPARE and own.hp > 2:
            return None
        return choice_id, "a_card_a_skill_lends"
    cost, choice_id = lent[0]
    # the card lent its kind is spent where it is spare, or where the computer is down to two vigour; the real one always
    if cost > 2 * SPARE and own.hp > 2:
        return None
    return choice_id, "a_card_lent_its_kind"


def _wild_lent_cost(view: ObservationView, own: ObservedPlayer, option, beliefs) -> float:
    """What answering with what a skill of the wild kingdom offers costs kept here: the card it stands for, or
    nothing where the offer is the skill's own doing (猛攻 turns the top of the pile)."""
    card_id = option.value
    return 0.0 if card_id is None else kept_here(view, own, card_id, beliefs)
