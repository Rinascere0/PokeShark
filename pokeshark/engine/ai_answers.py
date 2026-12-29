"""How the computer answers the prompts that are not a skill's question, at every difficulty.

无懈可击 by what the trick is worth to the computer's side on the seat it is aimed at; 救援 by whose life it is and by
what the card is worth kept; the questions of the equipment cards (寒冰剑, 雌雄双股剑, 方天画戟, 贯石斧, 青龙偃月刀,
麒麟弓) and of 反馈 by what either way is worth; 护驾 and 激将 by whose call it is; 裸衣 by whether the hand holds
anything the skill would make stronger; the 杀 that 借刀杀人 forces out of the computer is kept where it would hit a
seat on the computer's side.  One rule for the three difficulties: they differ in what they believe of the seats they
cannot see (``beliefs``), not in the rule.  ``ai._simple_option`` asks ``answer`` before its other rules
of the prompts; None says that the kind is not answered here.
"""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID, CardCategory, is_kill_kind
from pokeshark.engine.actions import DecisionRequest
from pokeshark.engine.ai_beliefs import is_against, may_help, simple_beliefs
from pokeshark.engine.ai_cards import (
    _HORSES_MINUS,
    _HORSES_PLUS,
    _WEAPON_WORTH,
    _kinds,
    _missing,
    _no_dodge,
    _no_kill,
    _own,
    _price_of_wounding,
    _public_equipment,
    _side,
)
from pokeshark.engine.ai_skills import FRESH, HEAL, SPARE, _cheapest, kept_here
from pokeshark.engine.ai_view import _visible_definition
from pokeshark.engine.observation import ObservedPlayer, ObservationView

LIFE = 30
"""What a seat's last vigour is worth over the one before it: lose it and the seat is out."""

TURN = 24
"""What a seat loses when its play phase is skipped (乐不思蜀): near a vigour."""

_ARMOUR_WORTH = {"bagua_formation": 30, "renwang_shield": 26}
"""What an armour does for the one wearing it (``ai_cards._equipment_worth`` says the same)."""

_HURTS = {"duel", "dismantle", "steal", "indulgence", "bingliang", "fire_attack", "barbarians", "arrows", "lightning",
          "borrow_sword"}
"""The tricks that hurt the seat they are aimed at.  兵粮寸断 and 火攻 are among them since 2026-12-29: until then a
window of 无懈可击 over either was worth nothing to the computer, and the lord's side let both through to the lord."""

_HELPS = {"draw_two", "peach_garden"}
"""The tricks that do the seat good.  A 五谷丰登 is not among them: one card of choice is worth about what the
无懈可击 kept is (8), so it is never answered either way -- to list it here at that worth were a rule with nothing
to decide."""


def answer(view: ObservationView, request: DecisionRequest,
           beliefs: dict[str, dict[str, float]] | None = None) -> tuple[str | tuple[str, ...], str] | None:
    """How the computer answers ``request``; None where no rule here covers its kind.  ``beliefs`` is what it holds of
    the seats it cannot see (``None``: the simple computer's)."""
    rule = _RULES.get(request.kind)
    if rule is None:
        # the prompts of the environments (the pack 万象天境) have their rules apart; None says the kind is not theirs
        from pokeshark.engine.ai_environment import environment_answer

        return environment_answer(view, request, beliefs)
    return rule(view, request, beliefs if beliefs is not None else simple_beliefs(view))


# -- what things are worth here ---------------------------------------------------------------------------------------


def _seat(view: ObservationView, player_id) -> ObservedPlayer | None:
    return next((player for player in view.players if player.player_id == player_id), None)


def _wound_worth(target: ObservedPlayer) -> float:
    """What one point of damage is worth where it lands: a vigour, and where it is the seat's last, the seat."""
    return HEAL + (LIFE if target.hp <= 1 else 0)


def _worth_worn(kind_id: str) -> float:
    """What an equipment card does for the one wearing it, as the computer can tell from where it sits: the armour and
    the horse that keeps the others away by what they are worth to anyone, a weapon by what it is, the horse that
    brings the others nearer by little."""
    if kind_id in _ARMOUR_WORTH:
        return _ARMOUR_WORTH[kind_id]
    if kind_id in _HORSES_PLUS:
        return 24
    if kind_id in _HORSES_MINUS:
        return 8
    return 16 + _WEAPON_WORTH.get(kind_id, 4)


def _worth_of(card_id: str) -> float:
    """What the card named does for the seat that has it on (a card of the equipment or of a judgement area)."""
    definition = _visible_definition(card_id)
    return _worth_worn(definition.kind_id) if definition else 0.0


def _lent_as_kill(view: ObservationView, own: ObservedPlayer, option) -> bool:
    """Whether the option names a card of the hand that a skill lends as a 杀: 武圣 (a red card) or 龙胆 (a 闪) --
    or 王牌, the sole card of the hand standing for what is asked for (2026-12-24, PENDING 125: the ace's card was
    taken for a 杀 of the hand, and the blade's window never chose it as the spare).  The engine offers these among
    the 杀 it offers, by the card alone."""
    definition = _visible_definition(option.value) if isinstance(option.value, str) else None
    if definition is None:                     # the 杀 of the hand are taken before this is asked
        return False
    if ("wusheng" in own.skills and definition.suit.value in {"hearts", "diamonds"}
            or "longdan" in own.skills and definition.kind_id == "shan"):
        return True
    return ("wangpai" in own.skills and own.hand_count == 1
            and CARD_KIND_BY_ID[definition.kind_id].category is CardCategory.BASIC
            and not is_kill_kind(definition.kind_id))


def _is_a_kill(option) -> bool:
    """Whether the option names a card of the hand that is a 杀 -- a plain, a fire or a thunder one (the 军争篇's two
    kinds since 2026-12-23); the two cards of 丈八蛇矛 stand for a 杀 by no id of a card of that kind."""
    definition = _visible_definition(option.value) if isinstance(option.value, str) else None
    return definition is not None and is_kill_kind(definition.kind_id)


def _worth_kept(view: ObservationView, own: ObservedPlayer, option, beliefs) -> float:
    """What keeping the card the option names is worth here (``kept_here``: a card of the hand, or a piece the computer
    wears that the prompt offers -- 贯石斧, 武圣, 急救 may spend one); a card that a skill of the wild kingdom lends,
    which the option names by no id, is worth a card not seen."""
    return kept_here(view, own, option.value, beliefs) if isinstance(option.value, str) else FRESH


def _by_kept(view: ObservationView, own: ObservedPlayer, options, beliefs) -> list:
    """The options by what keeping their card is worth here, the least first."""
    return sorted(options, key=lambda option: (_worth_kept(view, own, option, beliefs), option.choice_id))


def _passing(request: DecisionRequest, reason: str) -> tuple[str, str] | None:
    option = next((option for option in request.options if option.category == "pass"), None)
    return (option.choice_id, reason) if option else None


def _half_heart(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str]:
    """The draft's 半心 (v0.8.3): one armour, or one more of vigour上限 that starts spent (the hero is dealt its
    full vigour, so the second route opens already hurt).  The armour is worth a whole blow at once; the upper
    bound pays out only through heals later.  One rule for every difficulty and every hero, as the choice is
    a property of the opening and not of the table."""
    return ("armor", "the_armour_shields_a_whole_blow_at_once")


def _forced_kill(view: ObservationView, request: DecisionRequest) -> ObservedPlayer | None:
    """The seat 借刀杀人 makes the computer aim a 杀 at, where that is what is asked for.  The trick's record names
    the seat that holds the weapon first and the one aimed at second; the 杀 it forces out of the former leaves no
    record of its own, and the request says only whom the 杀 is for."""
    last = view.public_actions[-1] if view.public_actions else None
    aimed = dict(request.context).get("target_id")
    if last is None or last.kind_id != "borrow_sword" or len(last.target_ids) != 2 or last.target_ids[0] != view.viewer_id:
        return None
    return _seat(view, aimed) if last.target_ids[1] == aimed else None


def _struck_seat(view: ObservationView) -> ObservedPlayer | None:
    """The seat the computer's 杀 being resolved is aimed at: a card's question comes right after the public action
    that played it, and says nothing itself of the seat (寒冰剑, 贯石斧, 青龙偃月刀, 麒麟弓).  A play is recorded when
    its card is taken and not as it resolves, so that record is the last one seen; the 杀 that 借刀杀人 forced out of
    the computer is the exception (``_forced_kill``).  None where the last record is not the computer's own play at
    one seat."""
    last = view.public_actions[-1] if view.public_actions else None
    if last is None:
        return None
    if last.kind_id == "borrow_sword":
        return _seat(view, last.target_ids[1]) if len(last.target_ids) == 2 and last.target_ids[0] == view.viewer_id else None
    if last.actor_id != view.viewer_id or len(last.target_ids) != 1:
        return None
    return _seat(view, last.target_ids[0])


def _against(view: ObservationView, target: ObservedPlayer, beliefs) -> bool:
    """Whether the seat the computer's 杀 is aimed at is against it (流离 may have turned it on a seat on the
    computer's side, and 借刀杀人 may have forced it there)."""
    return is_against(view, _own(view), target, beliefs)


def _two_best(target: ObservedPlayer) -> float:
    """What the two best cards of a seat are worth to it that another may take off it: what it wears, by what each
    does for it, and a card of its hand that is not seen."""
    cards = sorted((_worth_worn(kind_id) for kind_id in _kinds(target.equipment_card_ids)), reverse=True)
    if target.hand_count:
        cards.append(FRESH)
    return sum(cards[:2])


# -- 无懈可击 ---------------------------------------------------------------------------------------------------------


def _hurt(view: ObservationView, target: ObservedPlayer, kind: str) -> float:
    """What a trick that hurts takes off the seat it is aimed at, if it takes effect."""
    if kind == "duel":
        # the seat named has to play 杀 first: with a card or two it runs out first more often than not
        return _wound_worth(target) * (1.0 if not target.hand_count else 0.75 if target.hand_count == 1 else 0.6 if target.hand_count == 2 else 0.45)
    if kind in {"dismantle", "steal"}:
        worn = max((_worth_worn(kind_id) for kind_id in _kinds(target.equipment_card_ids)), default=0)
        return max(worn, FRESH if target.hand_count else 0) + (4 if kind == "steal" else 0)
    if kind == "indulgence":
        return TURN + 2 * len(target.skills) + (4 if target.hand_count >= 4 else 0)
    if kind == "bingliang":
        return 2 * FRESH                               # the two cards of the draw phase the seat does not draw
    if kind == "fire_attack":
        return _wound_worth(target) / 2                # the wound, where the user holds a card of the suit shown: one in two
    if kind == "barbarians":
        return _wound_worth(target) * _no_kill(target)
    if kind == "arrows":
        return _wound_worth(target) * _no_dodge(target)
    if kind == "lightning":
        # three vigour where the judgement is a spade from 2 to 9: 25 of the rules' 160-card deck since the 军争
        # deck joined it (it was 8 of the upstream's 108; a pack on lays 4 more in -- 29 of 180, this prior is
        # half a point shy there)
        return _wound_worth(target) * 3 * 25 / 160
    return 12.0                                           # 借刀杀人: the seat's weapon, or a 杀 it did not mean to play


def _helped(target: ObservedPlayer, kind: str) -> float:
    """What a trick that does good gives the seat it is aimed at, if it takes effect."""
    if kind == "draw_two":
        return 2 * FRESH
    return HEAL if _missing(target) else 0.0              # 桃园结义


def _nullification(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """A window of 无懈可击: the card is spent where what it prevents -- or, where the trick was answered already,
    what it brings back -- on that seat is worth more to the computer's side than the card kept.  A seat that is as
    likely on the computer's side as against it is worth nothing either way: the card is kept.  And the card is not
    played at all where what it would do the seat is not the computer's to do (2026-12-29): it is not spent to do a
    seat good that is not on its side (``ai_beliefs.may_help``), nor to hurt one it may not hurt (``is_against`` --
    the lord, until then, 无懈可击'd the 无中生有 of a seat he took for the turncoat, that was his loyalist keeping
    quiet at one vigour)."""
    context = dict(request.context)
    target = _seat(view, context.get("target_id"))
    negate = _by_kept(view, _own(view), (option for option in request.options if option.category == "negate"), beliefs)
    if target is None or not negate:
        return None
    kind = str(context.get("trick_kind_id") or "")
    helps_target = (kind in _HURTS) is not bool(context.get("cancelled"))   # whether the card played now would do the seat good
    own = _own(view)
    if target.player_id != own.player_id:                   # on itself the worth alone decides
        if helps_target and not may_help(view, own, target, beliefs):
            return _passing(request, "the_seat_the_card_would_do_good_to_is_not_on_the_computer_s_side")
        if not helps_target and not is_against(view, own, target, beliefs):
            return _passing(request, "the_seat_the_card_would_hurt_may_not_be_hurt")
    what_it_does = _hurt(view, target, kind) if kind in _HURTS else -_helped(target, kind) if kind in _HELPS else 0.0
    on_the_computer_s_side = _side(view, _own(view), target, beliefs)
    effect = what_it_does * (1 - 2 * on_the_computer_s_side)    # what the trick taking effect is worth to the computer
    cancelled = bool(context.get("cancelled"))
    gain = effect if cancelled else -effect                     # the card switches the effect off, or on again
    option = negate[0]
    if gain > _worth_kept(view, _own(view), option, beliefs):
        return option.choice_id, ("restores_" if cancelled else "negates_") + "what_is_worth_more_than_the_card_kept"
    return _passing(request, "what_the_trick_does_there_is_not_worth_a_negate")


def _kill_response(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """A 杀 is asked for.  借刀杀人 has the computer aim one at a seat the user of the trick named: where that seat
    is on the computer's side the 杀 is kept and the weapon is the user's (until 2026-12-16 a loyalist killed its lord
    rather than give up a weapon, and in a game of two heroes a seat struck its partner).  Every other ask for a 杀
    -- a 决斗, a 南蛮入侵, a 借刀杀人 aimed at a seat against the computer -- is left to ``ai._simple_option``."""
    forced = _forced_kill(view, request)
    if forced is None or _against(view, forced, beliefs):
        return None
    return _passing(request, "refuses_the_kill_a_borrowed_sword_asks_at_a_seat_on_its_own_side")


# -- whose life, whose call -------------------------------------------------------------------------------------------


def _rescue(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """A seat is dying.  The computer brings itself back; another seat where it is more likely on the computer's side
    than against it; a turncoat the lord besides, where anyone else still lives (the game is lost with him: a 桃 is
    spent on him as on the computer itself, and on nothing else of his -- ``ai_beliefs._team_probability``); the 桃 of
    the hand before a card a skill lends (急救 of 华佗: a red one), and of either the one worth the least kept."""
    own = _own(view)
    dying = _seat(view, dict(request.context).get("target_id"))
    peaches = _by_kept(view, own, (option for option in request.options if option.category == "peach"), beliefs)
    if dying is None or not peaches:
        return None
    for_the_lord = (own.identity == "turncoat" and dying.identity == "lord"
                    and any(player.alive and player.player_id not in {own.player_id, dying.player_id} for player in view.players))
    if _side(view, own, dying, beliefs) <= 0.5 and not for_the_lord:     # itself is always on its own side
        return _passing(request, "the_dying_seat_is_not_on_the_computer_s_side")
    real = [option for option in peaches if option.choice_id.startswith("peach:")]
    if real:
        if dying.player_id == own.player_id:
            return real[0].choice_id, "a_peach_for_itself"
        return real[0].choice_id, ("a_peach_for_the_lord_it_cannot_win_without" if for_the_lord
                                   else "a_peach_for_a_seat_on_the_computer_s_side")
    if dying.player_id == own.player_id:
        return peaches[0].choice_id, "a_card_lent_as_a_peach_for_itself"
    return peaches[0].choice_id, ("a_card_lent_as_a_peach_for_the_lord_it_cannot_win_without" if for_the_lord
                                  else "a_card_lent_as_a_peach_for_a_seat_on_the_computer_s_side")


def _lord(view: ObservationView) -> ObservedPlayer | None:
    return next((player for player in view.players if player.identity == "lord" and player.alive), None)


def _hujia(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """The lord (曹操) asks a hero of 魏 for a 闪.  A seat the lord is not on the side of passes: the 闪 would turn a
    杀 aside that was aimed at somebody it is glad to see hit."""
    lord = _seat(view, dict(request.context).get("target_id"))
    flashes = _by_kept(view, _own(view), (option for option in request.options if option.category == "flash"), beliefs)
    if lord is None or not flashes:
        return None
    if _side(view, _own(view), lord, beliefs) <= 0.5:
        return _passing(request, "the_lord_is_not_on_the_computer_s_side")
    return flashes[0].choice_id, "a_flash_for_the_lord_on_the_computer_s_side"


def _jijiang(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """The lord (刘备) asks a hero of 蜀 for a 杀: as 护驾, and the 杀 that costs the least kept (a spare 杀, a red
    card with 武圣, a 闪 with 龙胆, two cards with 丈八蛇矛)."""
    lord = _lord(view)
    kills = [option for option in request.options if option.category == "kill"]
    if lord is None or not kills:
        return None
    if _side(view, _own(view), lord, beliefs) <= 0.5:
        return _passing(request, "the_lord_is_not_on_the_computer_s_side")
    own = _own(view)
    option = min(kills, key=lambda option: (
        sum(kept_here(view, own, card, beliefs) for card in str(option.value[-1]).split("|") if card), option.choice_id))
    return option.choice_id, "the_kill_worth_the_least_kept_for_the_lord_on_the_computer_s_side"


# -- the questions of the equipment cards ----------------------------------------------------------------------------


def _frost_sword(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """寒冰剑: the 杀 hit, and instead of its damage two cards of the seat may be thrown away.  Against a seat that is
    against the computer: the cards where the two best of them are worth more to the seat than the damage -- its
    armour and something else; not where the damage is the seat's last vigour.  Where the 杀 was turned on a seat on
    the computer's side, the lesser of the two.  The seat is not named in the question: it is the one the 杀 was
    aimed at."""
    yes = next((option.choice_id for option in request.options if option.category == "yes"), None)
    target = _struck_seat(view)
    if target is None or yes is None:
        return None
    taken = _two_best(target)
    damage = _wound_worth(target) - _price_of_wounding(_own(view), target)
    if _against(view, target, beliefs):
        the_cards, the_damage = "two_cards_are_worth_more_than_the_damage", "the_damage_is_worth_more_than_two_cards"
    else:
        the_cards, the_damage = "two_cards_cost_the_seat_less_than_the_damage", "two_cards_would_cost_the_seat_more_than_the_damage"
    return (yes, the_cards) if (taken > damage) == _against(view, target, beliefs) else _passing(request, the_damage)


def _card_choice_area(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """寒冰剑 asks which area of the seat to take a card out of: its equipment where any is offered -- the least a
    piece does for the one wearing it (a −1 马: 8) is more than a card of its hand that is not seen (6) --, else its
    hand.  A card of its judgement area is not taken: the sword takes hand cards and equipment."""
    target = _seat(view, dict(request.context).get("target_id"))
    offered = {option.category: option.choice_id for option in request.options}
    if target is None:
        return None
    if "equipment" in offered:
        return offered["equipment"], "the_equipment_is_worth_more_than_a_card_not_seen"
    if "hand" in offered:
        return offered["hand"], "a_card_of_the_hand"
    if "equipment" in offered:
        return offered["equipment"], "the_equipment"
    return None


def _card_choice_visible_card(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """寒冰剑 asks which card lying open to take: the one worth most to the seat that has it on."""
    cards = [option for option in request.options if option.category == "card" and isinstance(option.value, str)]
    if not cards:
        return None
    best = max(cards, key=lambda option: (_worth_of(option.value), option.choice_id))
    return best.choice_id, "the_card_worth_most_to_the_seat_wearing_it"


def _double_swords_target(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """雌雄双股剑 lets the seat the 杀 is aimed at choose: to throw a card of its hand away, or to let the attacker
    draw one.  A card that is spare here costs less than the card the attacker would draw; where none is, the
    attacker draws."""
    own = _own(view)
    spare = _by_kept(view, own, (option for option in request.options if option.category == "discard"), beliefs)
    draw = next((option.choice_id for option in request.options if option.category == "draw"), None)
    if not spare:
        return None
    if _worth_kept(view, own, spare[0], beliefs) < FRESH:
        return spare[0].choice_id, "a_spare_card_costs_less_than_the_card_the_attacker_would_draw"
    return (draw, "no_card_is_worth_less_than_the_card_the_attacker_would_draw") if draw else None


def _halberd_targets(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str | tuple[str, ...], str] | None:
    """方天画戟: the 杀 is the last card of the hand, and up to two more seats may be named with the first.  Every
    living seat against the computer that the 杀 could hurt is added, the easiest to hurt first; none in an armour
    a black 杀 does not pass (the colour of the 杀 is not told); never a seat on the computer's side."""
    own = _own(view)
    seats = {option.value: option for option in request.options if option.category == "target"}
    if not seats:
        return None
    piercing = "qinggang_sword" in _public_equipment(own)
    worth = {}
    for player_id, option in seats.items():
        player = _seat(view, player_id)
        if player is None or not is_against(view, own, player, beliefs):
            continue
        if "renwang_shield" in _public_equipment(player) and not piercing:
            continue
        worth[option.choice_id] = (_wound_worth(player) - _price_of_wounding(own, player)) * _no_dodge(player)
    taken = sorted((choice_id for choice_id in worth if worth[choice_id] > 0), key=lambda choice_id: (-worth[choice_id], choice_id))
    taken = taken[:max(0, request.max_choices)]
    if not taken:
        return (), "no_seat_against_the_computer_to_add"
    return (taken[0] if len(taken) == 1 else tuple(taken)), "the_seats_against_the_computer_that_are_easiest_to_hurt"


def _axe_payment(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str | tuple[str, ...], str] | None:
    """贯石斧: the 杀 was dodged, and two other cards make it hit after all.  They are the two worth the least kept,
    and they are given where the damage is worth more than they are -- never to a seat on the computer's side."""
    own = _own(view)
    cards = _by_kept(view, own, (option for option in request.options if option.category == "discard"), beliefs)[:2]
    if len(cards) < 2:
        return None
    target = _struck_seat(view)
    if target is None:
        return (cards[0].choice_id, cards[1].choice_id), "the_two_cards_worth_the_least_kept"
    if not _against(view, target, beliefs):
        return _passing(request, "the_seat_is_on_the_computer_s_side")
    paid = _worth_kept(view, own, cards[0], beliefs) + _worth_kept(view, own, cards[1], beliefs)
    if _wound_worth(target) - _price_of_wounding(own, target) > paid:
        return (cards[0].choice_id, cards[1].choice_id), "the_damage_is_worth_more_than_the_two_cards"
    return _passing(request, "the_two_cards_are_worth_more_than_the_damage")


def _qinglong_followup(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """青龙偃月刀: the 杀 was dodged, and another may be played at the same seat.  The 杀 of the hand worth the least
    kept (until 2026-12-16 the last option of the kind was taken, the two cards of 丈八蛇矛 before a 杀 of the hand);
    else what 武圣 or 龙胆 lends where it is spare here or the computer is down to two vigour (as ``lent_answer``);
    else the two cards of 丈八蛇矛 where the damage is worth more than they are (as the 贯石斧 is paid); not at a
    seat on the computer's side."""
    own = _own(view)
    target = _struck_seat(view)
    if target is not None and not _against(view, target, beliefs):
        return _passing(request, "the_seat_is_on_the_computer_s_side")
    offered = [option for option in request.options if option.category == "continue"]
    kills = _by_kept(view, own, (option for option in offered if _is_a_kill(option)), beliefs)
    if kills:
        return kills[0].choice_id, "the_kill_worth_the_least_kept"
    lent = [option for option in offered if _lent_as_kill(view, own, option)]
    if lent:
        cheapest = _by_kept(view, own, lent, beliefs)[0]
        if _worth_kept(view, own, cheapest, beliefs) <= 2 * SPARE or own.hp <= 2:
            return cheapest.choice_id, "a_card_lent_its_kind"
    spear = next((option.choice_id for option in request.options if option.choice_id == "continue:serpent_spear"), None)
    if spear is None:
        return None
    pair = _cheapest(view, own, own.own_hand_card_ids or (), beliefs, 2)
    paid = sum(kept_here(view, own, card, beliefs) for card in pair)
    if len(pair) < 2 or (target is not None and _wound_worth(target) - _price_of_wounding(own, target) <= paid):
        return None
    return spear, "two_cards_as_the_kill"


def _zhuque_fan(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """朱雀羽扇: the plain 杀 used as a fire one -- only where the seat it strikes wears the 藤甲 (the fire
    is one more against it, where the plain one is void)."""
    target = _struck_seat(view)
    if target is None:
        return None
    wears_tengjia = any((definition := _visible_definition(card_id)) is not None and definition.kind_id == "tengjia"
                        for card_id in target.equipment_card_ids or ())
    return ("yes", "the_struck_seat_wears_the_tengjia") if wears_tengjia else ("pass", "nothing_the_fire_makes_of_it")


def _fire_attack_show(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """火攻: the card shown to the one who used it.  No suit is safe to show -- the hand of the user is not seen,
    and every suit costs the same where it is matched (2026-12-25, the flow of the discard): the first card of the
    hand."""
    options = [option for option in request.options if option.category == "show" and isinstance(option.value, str)]
    return (options[0].choice_id, "the_first_card_of_the_hand") if options else None


def _fire_attack_discard(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """火攻: a hand card of the suit the target showed, thrown away for one fire damage.  Against a seat against
    the computer, and where the wound is worth more than the cheapest of them is to keep (as the 贯石斧 pays);
    never at a seat on the computer's side."""
    own = _own(view)
    target = _seat(view, dict(request.context or {}).get("target_id"))
    paying = _by_kept(view, own, (option for option in request.options if option.category == "discard"), beliefs)
    if target is None or not paying:
        return None
    if not _against(view, target, beliefs):
        return _passing(request, "the_seat_is_on_the_computer_s_side")
    if _wound_worth(target) - _price_of_wounding(own, target) > _worth_kept(view, own, paying[0], beliefs):
        return paying[0].choice_id, "the_damage_is_worth_more_than_the_card_kept"
    return _passing(request, "the_card_kept_is_worth_more_than_the_damage")


def _kirin_bow(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """麒麟弓: before the 杀's damage, a horse of the seat may be thrown away: the one worth most to the seat."""
    mounts = [option for option in request.options if option.category == "mount" and isinstance(option.value, str)]
    if not mounts:
        return None
    target = _struck_seat(view)
    if target is not None and not _against(view, target, beliefs):
        return _passing(request, "the_seat_is_on_the_computer_s_side")
    best = max(mounts, key=lambda option: (_worth_of(option.value), option.choice_id))
    return best.choice_id, "the_mount_worth_most_to_the_seat_wearing_it"


# -- what a skill takes, what a skill is given ------------------------------------------------------------------------


def _fankui(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """反馈: a card of the seat that dealt the damage.  The piece of its equipment that is worth most to it -- any
    piece is worth more to the one wearing it than a card of the hand that is not seen --, else a card of its hand."""
    worn = [option for option in request.options if option.category == "take_public" and isinstance(option.value, str)]
    hidden = next((option.choice_id for option in request.options if option.category == "take_hidden"), None)

    best = max(worn, key=lambda option: (_worth_of(option.value), option.choice_id)) if worn else None
    if best is not None:
        return best.choice_id, "the_equipment_worth_most_to_the_seat_wearing_it"
    return (hidden, "a_card_of_the_hand") if hidden else None


def _luoyi(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """裸衣: one card less drawn, and the 杀 and the 决斗 of this turn hit one harder.  Only where the hand holds
    what it would make stronger: a 杀 (a 火杀 and a 雷杀 too, since 2026-12-23) or a 决斗, or what 武圣, 龙胆 or
    丈八蛇矛 lend as one (until 2026-12-16 it was always taken, for a card less drawn and nothing to make stronger
    in the hand)."""
    own = _own(view)
    worn = _public_equipment(own)
    wusheng, longdan = "wusheng" in own.skills, "longdan" in own.skills
    hand = [definition for definition in (_visible_definition(card) for card in own.own_hand_card_ids or ()) if definition]
    attacks = sum(1 for definition in hand if (is_kill_kind(definition.kind_id) or definition.kind_id == "duel")
                  or (wusheng and definition.suit.value in {"hearts", "diamonds"})
                  or (longdan and definition.kind_id == "shan"))
    if "serpent_spear" in worn and len(hand) >= 2:
        attacks += 1
    if not attacks:
        return _passing(request, "nothing_in_the_hand_to_make_stronger")
    yes = next((option.choice_id for option in request.options if option.category == "yes"), None)
    return (yes, "a_kill_or_a_duel_in_the_hand_to_make_stronger") if yes else None


def _peasant_aid(view: ObservationView, request: DecisionRequest, beliefs) -> tuple[str, str] | None:
    """斗地主: the peasant who is left after its partner died may regain one vigour or draw two cards.  Healing at a
    whole vigour is wasted, so it draws then; a wounded peasant heals -- the vigour is worth more than the cards."""
    own = _own(view)
    heal = next((option.choice_id for option in request.options if option.choice_id == "heal"), None)
    draw = next((option.choice_id for option in request.options if option.choice_id == "draw"), None)
    if heal is None or draw is None:
        return None
    if own.hp >= own.max_hp:
        return (draw, "the_vigour_is_whole")
    return (heal, "the_vigour_is_worth_more_than_the_cards")


_RULES = {
    "peasant_aid": _peasant_aid,
    "nullification": _nullification,
    "duel_kill": _kill_response,
    "rescue": _rescue,
    "hujia": _hujia,
    "jijiang": _jijiang,
    "frost_sword": _frost_sword,
    "card_choice_area": _card_choice_area,
    "card_choice_visible_card": _card_choice_visible_card,
    "double_swords_target": _double_swords_target,
    "halberd_targets": _halberd_targets,
    "axe_payment": _axe_payment,
    "qinglong_followup": _qinglong_followup,
    "kirin_bow": _kirin_bow,
    "zhuque_fan": _zhuque_fan,
    "fire_attack_show": _fire_attack_show,
    "fire_attack_discard": _fire_attack_discard,
    "fankui": _fankui,
    "luoyi": _luoyi,
    "half_heart": _half_heart,
}
"""The prompts answered here, by kind."""
