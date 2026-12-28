"""What the skills of the wild kingdom are worth to the computer, and how their questions are answered.

Until stage 6 (#33) a button of the wild kingdom was worth what the skill said of itself (``ai_value`` by
``ai_want``): nine buttons said nothing of themselves and were never played, several offensive ones named their
target without asking whose side it was on, and the questions the skills ask were answered by the hints they
carry (``_by_hint`` of ``ai.py``), a few of which pick wrongly or not at all.  Here every button named below is
worth what it does by what the view shows (``score``), and the questions whose hint picks wrongly or falls
through are answered here (``answer``).  A skill not named here keeps what it says of itself; a question not
named here keeps the hint it carries.

The values are what one point of vigour, one card and one turn are worth to the rest of the pipeline (a card of
the hand by its kind, a blow by ``kill_value``, a turn face down by what the next turn would have done); they
are judged like every other worth by the arena, not by this file."""

from __future__ import annotations

from pokeshark.data.cards import CARD_BY_ID, SHA_KINDS
from pokeshark.engine.actions import DecisionRequest, GameAction, ActionIntent
from pokeshark.engine.observation import ObservationView, ObservedPlayer
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.ai_beliefs import HALF, _team_probability, is_against, may_help, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, _WEAPON_RANGE, card_score, kill_value
from pokeshark.engine.ai_skills import kept_here
from pokeshark.engine.ai_view import _distance_to, _visible_definition

_ONE_BLOW = 11
"""What dealing one point of damage to a seat against the computer is worth here."""
_ONE_CARD = 8
"""What one card drawn, gained or spared is worth here."""
_ONE_TURN = 15
"""What the computer's next turn, skipped face down, is worth here."""


def _own(view: ObservationView) -> ObservedPlayer:
    return next(player for player in view.players if player.player_id == view.viewer_id)


def _seat(view: ObservationView, player_id) -> ObservedPlayer | None:
    return next((player for player in view.players if player.player_id == player_id), None)


def _kind_of(card_id) -> str | None:
    definition = _visible_definition(card_id) if isinstance(card_id, str) else None
    return definition.kind_id if definition else None


def _pile_count(player: ObservedPlayer, pile_id: str) -> int:
    return sum(len(pile.card_ids) + pile.hidden for pile in player.piles if pile.pile_id == pile_id)


def _holds(view: ObservationView, own: ObservedPlayer, kind: str) -> bool:
    return any(_kind_of(card_id) == kind for card_id in own.own_hand_card_ids or ())


def _holds_a_kill(view: ObservationView, own: ObservedPlayer) -> bool:
    """Whether the hand holds a 杀 of any of its kinds -- a plain, a fire or a thunder one (PENDING 125, 2026-12-24:
    the five arms below took the plain kind alone, and a hand of nothing but 属性杀 laid none of them)."""
    return any(_kind_of(card_id) in SHA_KINDS for card_id in own.own_hand_card_ids or ())


def _reach(view: ObservationView, own: ObservedPlayer) -> int:
    """How far the computer's blows reach: one, or what the weapon it wears reaches."""
    for card_id in own.equipment_card_ids:
        definition = _visible_definition(card_id)
        if definition and definition.kind_id in _WEAPON_RANGE:
            return _WEAPON_RANGE[definition.kind_id]
    return 1


def _in_reach(view: ObservationView, own: ObservedPlayer, player: ObservedPlayer) -> bool:
    distance = _distance_to(view, player.player_id)
    return distance is not None and distance <= _reach(view, own)


def _foes(view: ObservationView, own: ObservedPlayer, beliefs) -> list[ObservedPlayer]:
    return [player for player in view.players if player.alive and player.player_id != own.player_id
            and is_against(view, own, player, beliefs)]


def _friends(view: ObservationView, own: ObservedPlayer, beliefs) -> list[ObservedPlayer]:
    """The other living seats the computer may do good to (``ai_beliefs.may_help``)."""
    return [player for player in view.players if player.alive and player.player_id != own.player_id
            and may_help(view, own, player, beliefs)]


# -- what a button is worth -------------------------------------------------------------------------------------------


def _dahan(view, own, action, beliefs, actions) -> int:
    """大喊 hurts everyone in reach and every survivor weaker than the computer may deem a 杀 back: the allies in
    reach and that revenge are what the flat value of the skill never saw."""
    enemies = allies = revenge = 0
    for player in view.players:
        if not player.alive or player.player_id == own.player_id or not _in_reach(view, own, player):
            continue
        if is_against(view, own, player, beliefs):
            enemies += 1
            revenge += player.hp < own.hp
        else:
            allies += 1
    value = _ONE_BLOW * (enemies - allies) - 12 * revenge
    return value if value >= 14 else DECLINED


def _dizhen(view, own, action, beliefs, actions) -> int:
    """地震 hurts everyone in reach without a source, and the computer itself loses a vigour where one of them is
    weaker: it goes off where the enemies it hurts outnumber the allies it hurts by enough to pay for the
    limited use."""
    enemies = allies = 0
    weaker = False
    for player in view.players:
        if not player.alive or player.player_id == own.player_id or not _in_reach(view, own, player):
            continue
        if is_against(view, own, player, beliefs):
            enemies += 1
            weaker = weaker or player.hp < own.hp
        else:
            allies += 1
    value = _ONE_BLOW * (enemies - allies) - (10 if weaker else 0) - 10
    return value if value >= 14 else DECLINED


def _dianran(view, own, action, beliefs, actions) -> int:
    """点燃 arms the computer's next 杀 with fire for a card of its hand: without a 杀 the arm is laid and
    nothing swings it."""
    return 25 if _holds_a_kill(view, own) else DECLINED


def _huawu(view, own, action, beliefs, actions) -> int:
    return 40 if _holds_a_kill(view, own) else DECLINED



def _yingxi(view, own, action, beliefs, actions) -> int:
    """影袭 deals one and takes one back where the target lives: it is worth the blow where the blow ends the
    target, and little where it does not."""
    target = _seat(view, action.intent.target_ids[0]) if action.intent.target_ids else None
    if target is None:
        return DECLINED
    if target.hp <= 1:
        return 12
    if target.hp == 2:
        return 6
    return DECLINED


def _zhadan(view, own, action, beliefs, actions) -> int:
    """炸蛋 spends a charge on a deemed 杀 or 决斗 without a limit of distance: worth what the blow is worth at
    the seat, less what the charge costs to feed."""
    target = _seat(view, action.intent.target_ids[0]) if action.intent.target_ids else None
    if target is None:
        return DECLINED
    value = kill_value(view, own, target, beliefs, None) - 6
    return value if value >= 10 else DECLINED


def _jingdian(view, own, action, beliefs, actions) -> int:
    """静电 arms one blow of this phase as thunder: worth the card where a 杀 is held to strike with."""
    return 15 if _holds_a_kill(view, own) else DECLINED


def _nilin(view, own, action, beliefs, actions) -> int:
    """逆鳞 strips a seat's scales and discards for them, then either hurts them and turns the computer face down
    or strips more seats.  How many scales the seat holds is not told the view: two is what the cap allows."""
    return 2 * 9 + 10 - _ONE_TURN


def _qipo(view, own, action, beliefs, actions) -> int:
    """气魄 spends a 气 to make the computer's own 杀 of the turn unanswerable.  Below three 气 the spend leaves
    the hero 忍气 -- the rescue of a dying seat -- and where the pile runs dry it leaves it with neither; it is
    laid only while the pile keeps 气魄 and the computer holds a 杀 to arm."""
    if _pile_count(own, "qi") >= 3 and _holds_a_kill(view, own):
        return 18
    return DECLINED


def _jinghua(view, own, action, beliefs, actions) -> int:
    """净化 is spent once a game on the seat whose fog is worth clearing: their fog discarded, and three or more
    of it turn them face down."""
    best = 0
    for player in _foes(view, own, beliefs):
        fog = _pile_count(player, "fog")
        worth = 7 * fog + (12 if fog >= 3 else 6)
        best = max(best, worth)
    return best if best >= 14 else DECLINED


def _zhuanshi(view, own, action, beliefs, actions) -> int:
    """切换姿态 costs a card to turn 守势 into 攻势: worth the blow it arms where the computer holds a 杀, and
    never the way back to 守势."""
    if "shoushi" in own.states and _holds_a_kill(view, own):
        return 8
    return DECLINED


def _yueguang(view, own, action, beliefs, actions) -> int:
    """月光 pays a card for a judgement that heals and feeds on red and hands the card on black: whichever way the
    judgement goes, the seat it names is done good -- so it is laid only where there is a seat the computer may do
    good to (``_friends``), and is worth more where one of them has vigour to regain.  Until 2026-12-29 it was
    started wherever a seat was wounded, and the seat it then had to name was the first offered: the lord's side
    healed a rebel five times in four hundred games."""
    friends = _friends(view, own, beliefs)
    if not friends:
        return DECLINED
    return 9 if any(player.hp < player.max_hp for player in friends) else 4


def _huiguang(view, own, action, beliefs, actions) -> int:
    """辉光 costs nothing and judges for a draw to feed (滋养) or a deemed blow on black (绽放): it is laid where the
    computer has a seat it may feed (``_friends``) or one it may strike (``_foes``), and the branch it takes says
    which (``_huiguang_what``).  Until 2026-12-29 it was laid wherever it was, the branch was always 滋养, and a
    rebel with no friend made the lord draw."""
    if _friends(view, own, beliefs):
        return 11
    return 6 if _foes(view, own, beliefs) else DECLINED


def _shengxing(view, own, action, beliefs, actions) -> int:
    """胜星 pays the ceiling of vigour (the cheaper of its two prices) to feed one card to each seat 热焰 paid a
    price for; how many that is is not told the view."""
    return 10


def _as_deemed(view, own, action, beliefs, actions) -> int:
    """舞步 and 技师 turn a card of the hand into another kind: worth what the kind is worth as a card of the
    hand, less what the card was worth kept here.  The 杀 of 技师 cannot be answered with a 闪."""
    intent = action.intent
    if not intent.card_id or not intent.choice:
        return None
    deemed = "kill" if intent.choice in ("sha", "sha_fire", "sha_thunder") else intent.choice
    targets = "".join(f":{named}" for named in intent.target_ids)
    shadow = GameAction(f"play:{deemed}:{intent.card_id}{targets}", action.label,
                        ActionIntent(intent.actor_id, intent.card_id, target_ids=intent.target_ids))
    base = card_score(view, shadow, beliefs, actions)
    if base is None:
        return None
    value = base - kept_here(view, own, intent.card_id, beliefs)
    if intent.skill_id == "jishi" and intent.choice == "sha":
        value += 8
    return round(value)


def _huanying(view, own, action, beliefs, actions) -> int:
    """幻影's button unmasks: the copied skills go, the disguise goes, and nothing comes back -- it is declined
    whatever the board, and is the one button that never fires (the plan's row 6)."""
    return DECLINED


_BUTTONS: dict[str, object] = {
    "huanying": _huanying,
    "dahan": _dahan,
    "dizhen": _dizhen,
    "dianran": _dianran,
    "huawu": _huawu,
    "yingxi": _yingxi,
    "zhadan": _zhadan,
    "jingdian": _jingdian,
    "nilin": _nilin,
    "qipo": _qipo,
    "jinghua": _jinghua,
    "zhuanshi": _zhuanshi,
    "yueguang": _yueguang,
    "huiguang": _huiguang,
    "shengxing": _shengxing,
    "wubu": _as_deemed,
    "jishi": _as_deemed,
}


def score(view: ObservationView, action: GameAction, beliefs, actions: tuple[GameAction, ...] = ()) -> int | None:
    """What a play-phase action of a skill of the wild kingdom is worth by what the view shows; None for anything
    else, so that what the skill says of itself stands.  A blow that names a seat on the computer's own side is
    not worth laying whatever the skill says -- the skills without a rule here included."""
    skill_id = action.intent.skill_id
    rule = _BUTTONS.get(skill_id) if skill_id else None
    if rule is None and skill_id not in _BUTTONS:
        skill = SKILLS.get(skill_id)
        if skill is None or not skill.offensive or not action.intent.target_ids:
            return None
    own = _own(view)
    if beliefs is None:
        beliefs = simple_beliefs(view)
    skill = SKILLS.get(skill_id)
    if (skill is not None and skill.offensive and action.intent.target_ids
            and (target := _seat(view, action.intent.target_ids[0])) is not None
            and not is_against(view, own, target, beliefs)):
        return DECLINED
    if rule is None:
        return None
    return rule(view, own, action, beliefs, actions)


# -- what the questions of the wild kingdom are answered --------------------------------------------------------------

def _card_options(request: DecisionRequest):
    return [option for option in request.options
            if option.category not in ("pass",) and isinstance(option.value, str)]


def _shengquan_card(view, own, request, beliefs):
    """升拳 pays a card of any area for a 杀 that does not count against the limit: what it pays is what is worth
    the least kept here (its hint said the most, which paid the armour for a blow)."""
    pool = _card_options(request)
    if not pool:
        return None
    ranked = sorted(pool, key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))
    return ranked[0].choice_id, "the_cards_worth_least_kept"


def _zashua_extra(view, own, request, beliefs):
    """杂耍 may add two targets to its 杀: the seats against the computer that can be named, the weakest first --
    its hint said nothing, and the answer fell to the pass."""
    seats = {player.player_id: player for player in view.players}
    foes = sorted((option for option in request.options if option.category != "pass"
                   and (seat := seats.get(option.value)) is not None and is_against(view, own, seat, beliefs)),
                  key=lambda option: (seats[option.value].hp, option.choice_id))
    taken = tuple(option.choice_id for option in foes[:2])
    if taken:
        return (taken[0] if request.max_choices == 1 else taken), "the_seats_against_it"
    passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
    if passed is not None:
        return passed, "no_seat_against_it_worth_naming"
    return (), "no_seat_against_it_worth_naming"


def _ezuo_target(view, own, request, beliefs):
    """恶作's trick names one seat per option: the seats against the computer, the weakest first -- where the
    trick is a duel its hint says nothing the pipeline knows."""
    seats = {player.player_id: player for player in view.players}
    pool = [option for option in request.options if option.category != "pass"]
    ranked = sorted((option for option in pool if (seat := seats.get(option.value)) is not None),
                    key=lambda option: (not is_against(view, own, seats[option.value], beliefs),
                                        seats[option.value].hp, option.choice_id))
    if ranked:
        return ranked[0].choice_id, "the_seats_against_it"
    passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passed, "no_seat_against_it_worth_naming") if passed is not None else None


def _nilin_what(view, own, request, beliefs):
    """逆鳞 asks whether to hurt its target -- and turn the computer face down -- or strip more seats: the strips
    while two seats with scales besides stand, the blow where they do not."""
    others = [player for player in view.players
              if player.alive and player.player_id != own.player_id and "lin" in player.states]
    taken = "more" if len(others) >= 2 else "hurt"
    option = next((option for option in request.options if option.choice_id == taken), None)
    if option is not None:
        return option.choice_id, ("strips_the_scales_of_the_others" if taken == "more"
                                  else "the_blow_where_no_other_scales_stand")
    return None


def _jinghua_who(view, own, request, beliefs):
    """净化 is spent on the seat against the computer whose fog is worth clearing; while none is, it is kept.
    The options of the ask carry the seat by its choice (``ask_one``'s options carry no value)."""
    seats = {player.player_id: player for player in view.players}
    best = None
    best_worth = 0
    for option in request.options:
        seat = seats.get(option.choice_id)
        if seat is None or not is_against(view, own, seat, beliefs):
            continue
        fog = _pile_count(seat, "fog")
        worth = 7 * fog + (12 if fog >= 3 else 6)
        if worth >= 14 and worth > best_worth:
            best, best_worth = option, worth
    if best is not None:
        return best.choice_id, "the_fog_worth_clearing"
    stop = next((option for option in request.options if option.choice_id == "stop"), None)
    if stop is not None:
        return stop.choice_id, "no_fog_worth_the_limited_use"
    return None


def _xifa_choose(view, own, request, beliefs):
    """戏法 asks whether to swap what the two wear in a slot or trade a card of the hand for a card of the hand:
    where the computer wears nothing the swap cannot give a piece away, else the trade does."""
    taken = "swap" if not own.equipment_card_ids else "trade"
    option = next((option for option in request.options if option.choice_id == taken), None)
    if option is not None:
        return option.choice_id, ("swaps_where_it_wears_nothing" if taken == "swap" else "trades_a_card_of_the_hand")
    return None


def _shengxing_pay(view, own, request, beliefs):
    """胜星 pays the ceiling of vigour or a vigour: the ceiling (its hint says so) -- a point of the ceiling is
    gone for the rest of the game, a point of vigour can end the computer."""
    option = next((option for option in request.options if option.choice_id == "max"), None)
    if option is not None:
        return option.choice_id, "pays_the_ceiling_of_vigour"
    return None


def _faguang_choose(view, own, request, beliefs):
    """发光 shows the hero's hand and lets each seat it named take one of three ways.  The hint took its first,
    so a friend holding a 杀 struck the hero and an enemy without one let it draw.  The chooser goes by whose
    side the hero stands on: an enemy is struck where a 杀 can be had, else a card of the shown hand is taken --
    where the deemed 杀 back could end the chooser (a vigour left, no 闪 to answer with) it lets the hero draw
    instead; a friend or a seat unknown lets the hero draw.  (2026-12-24, the AI line's owed follow-up.)"""
    hero = _seat(view, view.current_player_id)
    if hero is None:
        return None
    offered = {option.choice_id for option in request.options}
    if is_against(view, own, hero, beliefs):
        if "sha" in offered:
            return "sha", "strikes_the_enemy_hero"
        if "take" in offered and not (own.hp <= 1 and not _holds(view, own, "shan")):
            return "take", "takes_a_card_of_the_enemy"
    if "draw" in offered:
        return "draw", "lets_the_hero_draw"
    return None


def _huiguang_what(view, own, request, beliefs):
    """辉光 asks which branch before it judges: 滋养 feeds a seat (a card, the judgement card too on red), 绽放
    strikes one with a deemed 杀 on black.  There is a seat to feed, the first; only seats to strike, the second."""
    offered = {option.choice_id for option in request.options}
    taken = "ziyang" if _friends(view, own, beliefs) else "zhankai"
    if taken in offered:
        return taken, ("feeds_a_seat_on_its_side" if taken == "ziyang" else "strikes_a_seat_against_it")
    return None


def _may_offer_yaowen(view, own, request, beliefs):
    """妖吻 after a blow: the seat that took it chooses between handing the computer a card and letting the computer
    heal one wounded seat of its choosing.  Offered where a card may be had -- where the computer could heal itself or
    a friend, a seat against it hands the card over rather than see it; where every wounded seat is against it, that
    seat makes the computer heal one of its own: nothing is offered then (until 2026-12-29 the skill was offered
    wherever any seat was wounded, and the computer was made to heal a rebel)."""
    yes = next((option.choice_id for option in request.options if option.category in {"yes", "trigger"}), None)
    if yes is None:
        return None
    wounded = [player for player in view.players if player.alive and player.hp < player.max_hp]
    if any(may_help(view, own, player, beliefs) for player in wounded):
        return yes, "a_wounded_seat_on_its_side_or_a_card_from_the_seat_it_struck"
    passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
    return (passed, "every_wounded_seat_is_against_it") if passed is not None else None


def _yaowen_cost(view, own, request, beliefs):
    """妖吻 at the end of a turn without a blow: a red card for one vigour of another wounded seat -- paid only for a
    friend (``may_help``)."""
    wounded = [player for player in view.players if player.alive and player.player_id != own.player_id
               and player.hp < player.max_hp and may_help(view, own, player, beliefs)]
    if not wounded:
        passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
        return (passed, "no_wounded_seat_on_its_side") if passed is not None else None
    return None                                      # the card: the least kept, as the hint says


def _yaowen_choose(view, own, request, beliefs):
    """妖吻's other way round: the computer took the blow and chooses -- hand a card over, or let the hero heal a
    wounded seat of its choosing.  A seat on the computer's side heals its own; one against it is handed the card
    (the cheapest), which costs less than a vigour of its side."""
    heal = next((option.choice_id for option in request.options if option.choice_id == "heal"), None)
    give = next((option.choice_id for option in request.options if option.choice_id == "give"), None)
    hero = _seat(view, view.current_player_id)          # the one whose skill it is: the seat whose turn it is
    if heal is None or give is None:
        return None
    if hero is not None and may_help(view, own, hero, beliefs):
        return heal, "lets_a_seat_on_its_side_bring_back_a_vigour"
    return give, "a_card_costs_less_than_a_vigour_of_a_seat_against_it"


def _yakong_welcome(view, own, seat, beliefs, aimed_at_lord: bool) -> bool:
    """Whether 亚空 may turn the card on to the seat: one the computer may hurt (``is_against``) -- or, where the card
    was aimed at the lord and the computer is of his side, the turncoat (at least half believed): the lord's side
    goes for the rebels first, but a 杀 taken off him is worth laying on the turncoat."""
    if is_against(view, own, seat, beliefs):
        return True
    return aimed_at_lord and beliefs.get(seat.player_id, {}).get("turncoat", 0.0) >= HALF


def _yakong_card(view, own, request, beliefs):
    """亚空: a card to turn a 杀 or a 决斗 aimed at a neighbour on to another neighbour.  Paid only where the card is
    aimed at a seat the computer may do good to (``may_help``) and a third neighbour within its reach is one the card
    may be turned on to (``_yakong_welcome``): the seat is asked after the card is thrown away and has no way out,
    so the card is the place to decide.  The skill's place for the card says at whom the card is aimed and by whom
    (its ``context``): the two are never the seat the card may be turned on to.  Until 2026-12-29 the card was paid
    wherever any neighbour was against the computer, and with the aim of the card unknown: a loyalist that played a
    杀 at the turncoat beside it and had the lord for its only other neighbour was asked for a seat, and named him
    (38 times in 1,200 games)."""
    passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
    way_out = (passed, "no_seat_against_the_computer_to_turn_the_card_on_to") if passed is not None else None
    context = dict(request.context)
    aimed, source = context.get("target_id"), context.get("source_id")
    target = next((player for player in view.players if player.player_id == aimed), None)
    if target is None or not may_help(view, own, target, beliefs):
        return way_out                                   # unknown, or a seat the computer is glad to see struck
    aimed_at_lord = target.identity == "lord" and own.identity in {"lord", "loyalist"}
    near = [player for player in view.players
            if player.alive and player.player_id not in (own.player_id, aimed, source)
            and _distance_to(view, player.player_id) == 1]
    if not any(_yakong_welcome(view, own, player, beliefs, aimed_at_lord) for player in near):
        return way_out
    return None                                          # the card: the least kept, as the hint says


def _yakong_seat(view, own, request, beliefs):
    """亚空's seat: of the seats offered (the card's place has seen that there is one to turn the card on to,
    ``_yakong_card``) the one the computer may hurt, the easiest to hurt first; where none is, the turncoat; the
    lord last of all."""
    seats = {option.value: option for option in request.options if option.category == "target"}

    def order_of(player_id: str):
        player = _seat(view, player_id)
        believed = beliefs.get(player_id, {})
        return (not is_against(view, own, player, beliefs), -believed.get("turncoat", 0.0),
                _team_probability(view, own, player, beliefs), player.hp, player_id)

    if not seats:
        return None
    return seats[min(seats, key=order_of)].choice_id, "the_card_goes_on_to_the_seat_against_the_computer"


_ANSWERS: dict[str, object] = {
    "ask:faguang:choose": _faguang_choose,
    "huiguang:what": _huiguang_what,
    "yaowen": _may_offer_yaowen,
    "yaowen:cost": _yaowen_cost,
    "ask:yaowen:choose": _yaowen_choose,
    "yakong:card": _yakong_card,
    "yakong:seat": _yakong_seat,
    "shengquan:card": _shengquan_card,
    "zashua:extra": _zashua_extra,
    "ezuo:target": _ezuo_target,
    "nilin:what": _nilin_what,
    "jinghua:who": _jinghua_who,
    "xifa:choose": _xifa_choose,
    "shengxing:pay": _shengxing_pay,
}


def answer(view: ObservationView, request: DecisionRequest,
           beliefs: dict[str, dict[str, float]] | None = None) -> tuple[str | tuple[str, ...], str] | None:
    """How the computer answers a question a skill of the wild kingdom asks, where the hint it carries picks
    wrongly or falls through; None where no rule here covers the kind, so that the hint stands."""
    rule = _ANSWERS.get(request.kind)
    if rule is None:
        return None
    if beliefs is None:
        beliefs = simple_beliefs(view)
    return rule(view, _own(view), request, beliefs)
