"""What playing a card is worth to the computer: by the kind of card, by whom it names and by what lies on the table.

Every difficulty plays its cards by these values.  ``card_score`` takes what the computer believes of the seats it
cannot see: ``None`` stands for the simple computer, which goes by ``ai_beliefs.simple_beliefs`` (the roles that
are left and who struck the lord); the medium and the hard one are given what they believe.  A card whose
value is not positive is kept: the computer plays what has the greatest value first, until nothing positive is left.
What a card is answered with, and the skills, are ``ai.py``'s.
"""

from __future__ import annotations

from math import comb

from pokeshark.data.cards import (ALL_CARD_DEFINITIONS, CARD_DEFINITIONS, CARD_KIND_BY_ID, CardCategory,
                             is_kill_kind, KILL_NATURE)
from pokeshark.engine.actions import GameAction
from pokeshark.engine.ai_beliefs import (
    HALF,
    _a_rebel_lives,
    _team_probability,
    is_against,
    side_strength,
    simple_beliefs,
    turncoat_hunts,
)
from pokeshark.engine.ai_view import _known_allies, _public_equipment, _visible_definition, judgment_kinds
from pokeshark.engine.observation import ObservedPlayer, ObservationView

NEVER = -1000
"""The value of a card that can do nothing where it may go (a black 杀 at a 仁王盾): it is never chosen."""

DECLINED = -10
"""The value of a card that is not worth playing here (one that names a seat on the computer's own side)."""

_ARMOURS = frozenset({"bagua_formation", "renwang_shield", "baiyin_lion", "tengjia"})
_HORSES_PLUS = frozenset({"jueying", "dilu", "zhuahuangfeidian"})
_HORSES_MINUS = frozenset({"chitu", "dayuan", "zixing"})
_DELAYED_HARMFUL = frozenset({"indulgence", "lightning", "bingliang"})
"""The delayed tricks that hurt, as they lie in a judgement area (兵粮寸断 since it is a card of the rules,
2026-12-23: until 2026-12-29 it was not among them, and a friend was not freed of it)."""
_KILL_IN_HAND = 44 / 160
"""How much of the deck is a 杀; of a hand of ``n`` cards, the share with no 杀 in it is the rest to the ``n``th."""
_DODGE_IN_HAND = 24 / 160
"""The same for a 闪."""
_WEAPON_WORTH = {
    "crossbow": 16, "qinggang_sword": 12, "axe": 8, "frost_sword": 8, "qinglong_blade": 8,
    "serpent_spear": 6, "double_swords": 6, "halberd": 6, "kirin_bow": 5,
    "guzhu_dao": 6, "zhuque_fan": 3,          # the 军争 weapons (2026-12-23)
}
"""What a weapon is worth over having none, beyond its reach (the first two do what no plain 杀 does)."""
_WEAPON_RANGE = {
    "crossbow": 1, "double_swords": 2, "qinggang_sword": 2, "frost_sword": 2, "qinglong_blade": 3,
    "serpent_spear": 3, "axe": 3, "halberd": 4, "kirin_bow": 5,
    "guzhu_dao": 2, "zhuque_fan": 4,
}


def card_score(view: ObservationView, action: GameAction, beliefs: dict[str, dict[str, float]] | None = None,
               actions: tuple[GameAction, ...] = ()) -> int | None:
    """What playing ``action`` is worth now, if it is a card played or equipped as what it is; None for anything else
    (a skill's doing, a card a skill lends another kind to).  ``actions`` are all the actions the computer could take
    instead: what it holds for the seat named makes a card worth more (the armour goes before the 杀 at it).  Two
    skills of the standard heroes change what a card is worth to the one who holds them (``_by_own_skills``)."""
    value = _card_score(view, action, beliefs, actions)
    return value if value is None or value <= DECLINED else value + _by_own_skills(view, _own(view), action)


_IMMEDIATE = frozenset({"duel", "dismantle", "steal", "draw_two", "harvest", "barbarians", "arrows", "peach_garden", "borrow_sword"})
"""The tricks that take effect at once (集智 draws a card for each of them)."""
_ENVIRONMENT_PLAYS = frozenset(kind.kind_id for kind in CARD_KIND_BY_ID.values()
                               if kind.category is CardCategory.ENVIRONMENT) | {"rapid_spin", "defog", "heal_bell", "substitute"}
"""The cards of the pack 万象天境 whose play is worth what ``ai_environment`` says."""


def _by_own_skills(view: ObservationView, own: ObservedPlayer, action: GameAction) -> int:
    """集智 (黄月英) draws a card for every trick she uses: each is worth a card more to her.  无双 (吕布) makes her 杀
    ask for two 闪 and her side of a 决斗 for two 杀 at a time: both are worth more."""
    head, kind_id = action.action_id.split(":", 2)[:2]
    if head != "play":
        return 0
    if kind_id in _IMMEDIATE and _has(own, "jizhi"):
        return 6
    if kind_id in {"kill", "duel"} and _has(own, "wushuang"):
        return 12
    return 0


def _card_score(view: ObservationView, action: GameAction, beliefs: dict[str, dict[str, float]] | None,
                actions: tuple[GameAction, ...]) -> int | None:
    intent = action.intent
    if intent.skill_id or not intent.card_id or not action.action_id.startswith(("play:", "equip:", "recast:")):
        return None
    if action.action_id.startswith("recast:"):
        if _visible_definition(intent.card_id).kind_id == "iron_chain":
            return 30                # 铁索连环 recast: the card goes for a fresh one: hand-neutral, one drawn
        return 2                     # an environment card recast (2026-12-27, the user's word: 所有环境牌均可重铸):
                                     # under any use of its own, so the computer lays what it can and recasts what it cannot
    head, kind_id = action.action_id.split(":", 2)[:2]
    own = _own(view)
    simple = beliefs is None
    if simple:
        beliefs = simple_beliefs(view)
    if head == "equip":
        return _equip_score(view, own, kind_id, beliefs)
    # in the order the intent names them: 借刀杀人 says who holds the weapon and whom its 杀 is aimed at
    targets = [next(player for player in view.players if player.player_id == named) for named in intent.target_ids]
    if kind_id == "tao":
        return _peach_score(own)
    if kind_id == "draw_two":
        return 85
    if kind_id == "jiu":
        # drunk, the next 杀 of this turn deals one more: only where a 杀 of the hand is there to be strengthened and
        # would be played while the drink lasts (``_strengthens_a_kill``) -- the drink is spent by the 杀 it
        # strengthens and goes with the turn where none follows: a card thrown away
        return 40 if _strengthens_a_kill(view, own, beliefs, actions) else DECLINED
    if kind_id == "iron_chain":
        # the chain itself is worth little to the computer (the recast is the better hand), and it is laid on a seat
        # the computer may hurt: until 2026-12-29 it was laid on whoever was named first, the computer's own lord among
        return 6 if is_against(view, own, targets[0], beliefs) else DECLINED
    if kind_id == "bingliang":
        harm = _harm_score(view, own, targets[0], beliefs, 48, extra=_danger(targets[0]))
        return DECLINED if harm is None else harm
    if kind_id == "fire_attack":
        return _fire_attack_score(view, own, targets[0], beliefs, intent.card_id, simple)
    if kind_id == "lightning":
        return _lightning_score(view, own, beliefs, simple)
    if kind_id == "harvest":
        # every seat draws a card and the computer chooses first: worth it where its side draws more of them than not
        return _or_declined(26 - round(14 * _table_units(view, own, beliefs, lambda player: 1.0, harm=True)))
    if kind_id == "barbarians" or kind_id == "arrows":
        answers = _no_kill if kind_id == "barbarians" else _no_dodge
        if _sweep_kills_a_friend(view, own, beliefs, answers):
            return DECLINED                     # 南蛮入侵 and 万箭齐发: no sweep where a seat on the computer's side would take it
        units = _table_units(view, own, beliefs, lambda player: answers(player) * (1 + 0.06 * _seat_value(player)),
                             harm=True, wound=answers)
        return min(90, round(26 * units)) if units > 0 else DECLINED
    if kind_id == "peach_garden":
        return _or_declined(20 * _missing(own) + round(16 * _table_units(
            view, own, beliefs, lambda player: 1.0, counts=lambda player: _missing(player) > 0)))
    if kind_id in _ENVIRONMENT_PLAYS:
        # an environment card or one of the four tricks of the pack 万象天境: worth what it does to the table and to
        # the seat it names (``ai_environment``; said there, for it stands on this module's own words)
        from pokeshark.engine.ai_environment import environment_score

        return environment_score(view, own, action, beliefs)
    if not targets:
        return 0
    if kind_id == "kill":
        return _kill_score(view, own, targets[0], beliefs, action)
    if kind_id == "duel":
        return _duel_score(view, own, targets[0], beliefs, action, depth=not simple)
    if kind_id == "dismantle" or kind_id == "steal":
        return _spoil_score(view, own, targets[0], beliefs, 44 if kind_id == "dismantle" else 54, action, actions)
    if kind_id == "indulgence":
        harm = _harm_score(view, own, targets[0], beliefs, 56, extra=_danger(targets[0]))
        return DECLINED if harm is None else harm
    if kind_id == "borrow_sword" and len(targets) >= 2:
        return _borrow_score(view, own, targets[0], targets[1], beliefs)
    return 0


def _own(view: ObservationView) -> ObservedPlayer:
    return next(player for player in view.players if player.player_id == view.viewer_id)


def _or_declined(score: int) -> int:
    return score if score > 0 else DECLINED


def _peach_score(own: ObservedPlayer) -> int:
    """A 桃 in the computer's own play phase.  Kept in the hand it brings its holder back from dying on anyone's turn,
    which is worth more than the vigour it gives now: so it is played only where it would be thrown away at the end
    of the turn (the hand is over what may be kept), or the computer is down to one vigour, or it holds another."""
    missing = _missing(own)
    if not missing:
        return DECLINED
    peaches = sum(1 for card_id in own.own_hand_card_ids or () if card_id in _of_kind("tao"))
    if own.hp > 1 and own.hand_count <= own.hp and peaches < 2:
        return DECLINED
    return 100 + 5 * missing


_OF_KIND: dict[str, frozenset[str]] = {}


def _of_kind(kind_id: str) -> frozenset[str]:
    """The cards the deck may hold that are of a kind, by their physical ids (the rules' cards, and the prints of the pack
    万象天境 where it is on)."""
    if kind_id not in _OF_KIND:
        _OF_KIND[kind_id] = frozenset(f"card:{definition.definition_id}" for definition in ALL_CARD_DEFINITIONS
                                      if definition.kind_id == kind_id)
    return _OF_KIND[kind_id]


def _missing(player: ObservedPlayer) -> int:
    return max(0, player.max_hp - player.hp)


def _has(player: ObservedPlayer, skill: str) -> bool:
    return skill in player.skills


def _worn_in_slot(own, slot: str) -> str | None:
    """The kind of what the seat wears in ``slot``, by the order of its equipment zone: a slot can hold a second
    card where the first is the one marked 切裂 (it stays while its holder lives), and which of the two a rule
    reads must not come by the order of a set -- the set's order is the process's (2026-12-23)."""
    for card_id in own.equipment_card_ids or ():
        definition = _visible_definition(card_id)
        if definition is not None and _slot(definition.kind_id) == slot:
            return definition.kind_id
    return None


def _kinds(card_ids) -> set[str]:
    return {definition.kind_id for card_id in card_ids if (definition := _visible_definition(card_id))}


def _colour(action: GameAction) -> str | None:
    definition = _visible_definition(action.intent.card_id)
    if definition is None:
        return None
    return "black" if definition.suit.value in {"spades", "clubs"} else "red"


def _side(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> float:
    """How likely the seat is on the computer's side (1 for the computer itself)."""
    return _team_probability(view, own, target, beliefs)


def _enemy(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> bool:
    return target.player_id != own.player_id and _side(view, own, target, beliefs) < 0.5


def _seat_value(target: ObservedPlayer) -> int:
    """How worth hurting the seat is: it is nearer dying, and it has little to answer with."""
    value = 6 * min(3, _missing(target))
    if target.hp <= 1:
        value += 14
    return value + 5 * max(0, 3 - target.hand_count)


def _danger(target: ObservedPlayer) -> int:
    """How much the seat is worth stopping for a turn: its skills, its cards, what it has equipped."""
    return len(target.skills) + (2 if target.hand_count >= 4 else 0) + 3 * len(target.equipment_card_ids)


HEAL_OF_ONE = 26
"""What one vigour is worth (``ai_skills.HEAL`` says the same; that module is loaded after this one)."""

FIRE_ATTACK_WOUND = 30
"""What the wound of a 火攻 is worth where the computer holds a card of every suit -- less the card it throws away for
it -- by the chance it holds one of the suit the seat shows: the suits its other cards are of, a fourth each.  The
simple computer, that does not count the suits of its hand, is given half of it."""

FIRE_ATTACK_SURE = 0.5
"""The chance the simple computer gives itself of matching the suit shown."""

FRIEND_MAY_DIE = 0.5
"""How likely the wound of a sweep has to be, for the sweep not to be played at all where it would fall on a seat on
the computer's side (南蛮入侵, 万箭齐发): no card to answer with more often than not."""

FRIEND_AT_RISK = 2
"""The vigour such a seat may have at the most: at two or less the wound leaves it one 杀 from its end, and the lord's
end is the game -- the sweep is kept until the seat can answer (until 2026-12-29 it was held back only where the seat
was at its LAST vigour, and a loyalist's 南蛮入侵 landed on a lord of two vigour with an empty hand as readily as on
the rebels)."""


def _fire_attack_score(view, own, target, beliefs, card_id, simple: bool) -> int:
    """火攻: the seat shows a card of its hand and the computer throws a card of that suit away for one wound of fire.
    The wound is worth what a blow at the seat is (``_harm_score``: DECLINED where the seat may not be hurt), by the
    chance the computer holds a card of the suit shown.  Until 2026-12-29 the card was worth 14 at whoever was named,
    and the computer's own side was fire-attacked as readily: its loyalist laid it on the lord (twice in five games),
    who read that as a rebel's doing and went for him from then on."""
    if not target.hand_count:
        return DECLINED                          # nothing to show: the card would be thrown away
    suits = {definition.suit.value for other in own.own_hand_card_ids or ()
             if other != card_id and (definition := _visible_definition(other))}
    chance = FIRE_ATTACK_SURE if simple else len(suits) / 4
    score = _harm_score(view, own, target, beliefs, round(FIRE_ATTACK_WOUND * chance), extra=_danger(target),
                        damage=True, lethal=target.hp <= 1)
    return DECLINED if score is None else score


def _no_kill(player: ObservedPlayer) -> float:
    return (1 - _KILL_IN_HAND) ** player.hand_count


def _no_dodge(player: ObservedPlayer) -> float:
    return (1 - _DODGE_IN_HAND) ** player.hand_count


def _harm_score(view, own, target, beliefs, base: int, *, extra: int = 0, lord: int = 25, damage: bool = False,
               lethal: bool = False, first: bool = True) -> int | None:
    """A card that hurts one seat: None where the seat may not be hurt (``ai_beliefs.is_against``: the card is not
    named at it); else the more the easier to hurt, by how surely the seat is against the computer (the whole of it,
    and not only the seat's worth, for a blow that may land on a friend is worth no more than that).  ``damage`` for
    one that wounds: what the seat's skills take from the computer in return is taken off (``_price_of_wounding``).
    ``lethal`` for one that would take the seat's last vigour: what its death gives and costs is added
    (``_kill_prize``).  What the computer's own identity adds to the worth of the blow is in ``_goes_first``; with
    ``first`` false it is left out, for a card whose blow may not land at all (``_duel_score`` adds it by the chance
    the duel has of being won)."""
    with_me = _side(view, own, target, beliefs)
    if not is_against(view, own, target, beliefs):
        return None
    score = round((base + _seat_value(target) + extra) * (1 - with_me))
    if damage:
        score -= _price_of_wounding(own, target)
    if first:
        score += _goes_first(view, own, target, beliefs, lord)
    if lethal:
        score += _kill_prize(view, own, target, beliefs, with_me)
    return score


def _goes_first(view, own, target, beliefs, lord: int) -> int:
    """What the computer's own identity adds to the worth of hurting the seat: a rebel's card is worth more at the
    lord where the rebels rush him (``rushes_the_lord``, by ``lord``), and at the loyalist where they take him out
    first (``THE_LOYALIST_FIRST``); the lord's side goes for the rebels first (``THE_REBELS_FIRST``, by how surely the
    seat is one); a turncoat goes for the side that has the more strength (``_balance``)."""
    believed = beliefs.get(target.player_id, {})
    if own.identity == "rebel":
        if rushes_the_lord(view, own, beliefs):
            return lord if target.identity == "lord" else 0
        return 0 if target.identity == "lord" else round(THE_LOYALIST_FIRST * believed.get("loyalist", 0.0))
    if own.identity in {"lord", "loyalist"}:
        return round(THE_REBELS_FIRST * believed.get("rebel", 0.0))
    if own.identity == "turncoat":
        return _balance(view, own, target, beliefs)
    return 0


RUSH_AT = 2
"""The rebels rush the lord where he is this low in vigour, whatever else the table says."""

THE_LOYALIST_KNOWN = 0.6
"""How surely a hidden seat has to be believed the loyalist for the rebels to take him out before the lord."""

THE_LOYALIST_FIRST = 12
"""How much the more the loyalist is worth hurting to the rebels where they go for him first."""


def rushes_the_lord(view, own, beliefs) -> bool:
    """Whether the rebels' blows go for the lord himself (the user's rule of 2026-12-29: 反贼根据场况优先攻击主公或忠臣；身份推断
    不明确时无脑先攻击主公).  They do where no seat is made out for the loyalist, where the lord is near his end
    (``RUSH_AT``), or where the rebels have no less strength on the table than the lord's side (``ai_beliefs.
    side_strength``): they can finish him.  Where the loyalist is made out and the lord's side is the stronger, the
    loyalist goes first -- the rebels cannot out-fight the two of them while both stand, and his death brings three
    cards.  A seat that is more likely another rebel is no loyalist: the share is read off every hidden seat."""
    lord = next((player for player in view.players if player.identity == "lord"), None)
    if lord is None or lord.hp <= RUSH_AT:
        return True
    loyalist = max((beliefs.get(player.player_id, {}).get("loyalist", 0.0) for player in view.players
                    if player.alive and player.identity is None), default=0.0)
    if loyalist < THE_LOYALIST_KNOWN:
        return True
    return side_strength(view, beliefs, "rebel") >= side_strength(view, beliefs, "lord side")


THE_REBELS_FIRST = 12
"""How much the more a rebel is worth hurting to the lord's side, by how surely the seat is one: it is he who is out
for the lord, and three cards come for his death."""


A_SEAT = 30
"""What a seat's death is worth against the side it is on, before what the rules give for it (``_kill_prize``): as much
as its last vigour is worth to itself (``ai_answers.LIFE``), though a game is lost by a side and not by a seat."""

REBEL_BOUNTY = 18
"""What the three cards are worth that the rules give whoever causes a rebel's death: three not seen yet
(``ai_skills.FRESH`` each)."""

THE_GAME = 50
"""What a blow is worth over its damage where it wins the game then and there: a rebel's at the lord's last vigour."""

A_TURNCOAT_FIRST = 12
"""内奸: how much the more a seat of the side the turncoat goes for now is worth hurting to it (``ai_beliefs.
turncoat_hunts``): a rebel's death brings three cards, and the lord's loyalist has to fall before the lord or the
turncoat faces the two of them.  The lord comes last, and ``ai_beliefs._team_probability`` keeps the turncoat off him
until then."""

A_REBEL_FIRST = A_TURNCOAT_FIRST
"""The name ``_balance``'s worth was read by until 2026-12-29 (the tests import it): the same number."""


def _kill_prize(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs, with_me: float) -> int:
    """What there is to gain and to lose where the computer's blow would take the seat's last vigour, by the rules of
    the five-player game and by what is believed of the seat.  A rebel's death draws three cards for whoever caused
    it; the lord who causes a loyalist's throws away every card he holds, hand and equipment; a rebel who takes the
    lord's last vigour wins the game.  A seat that may be on the computer's own side is left alone the more surely as
    it may be: wounding it is a loss counted by ``_harm_score``, its death one the rules do not give back."""
    if own.identity == "rebel":
        if target.identity == "lord":
            return THE_GAME
        return -round(A_SEAT * with_me)
    believed = beliefs.get(target.player_id, {})
    prize = round(REBEL_BOUNTY * believed.get("rebel", 0.0))
    if own.identity == "lord":
        held = sum(worth_taking(card_id) for card_id in own.own_hand_card_ids or ())
        held += sum(_equipment_worth(view, own, kind, beliefs) for kind in _kinds(own.equipment_card_ids))
        prize -= round((A_SEAT + held) * believed.get("loyalist", 0.0))
    else:
        prize -= round(A_SEAT * with_me)
    return prize


def _balance(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> int:
    """内奸: what the seat's side adds to the worth of hurting it, by which side has the more strength on the table
    (the user's rule of 2026-12-29: 主+忠 >= 反，先攻击忠，否则攻击反; ``ai_beliefs.turncoat_hunts``).  The seat is worth
    the more where it is of the side the turncoat goes for now, at least ``HALF`` surely (``is_against`` lets no other
    be hurt); the lord is worth the more once they are alone and no sooner.  Until 2026-12-29 the worth rose with how
    surely the seat was a rebel, whatever the table's strength, and the turncoat struck at rebels and the lord's side
    alike from its first turn."""
    if target.identity == "lord":
        alone = not any(player.alive and player.player_id not in {own.player_id, target.player_id} for player in view.players)
        return A_TURNCOAT_FIRST if alone else -A_TURNCOAT_FIRST
    believed = beliefs.get(target.player_id, {})
    hunted = sum(believed.get(role, 0.0) for role in turncoat_hunts(view, beliefs))
    return A_TURNCOAT_FIRST if hunted >= HALF else -A_TURNCOAT_FIRST


_WOUNDING = {"ganglie": 12, "yiji": 6, "jianxiong": 3}
"""What it costs the computer to wound a seat that has the skill: 刚烈 brings a judgement, and three times in four the
source gives a vigour or two cards; 遗计 draws the seat two cards; 奸雄 hands it the card that wounded it."""


def _price_of_wounding(own: ObservedPlayer, target: ObservedPlayer) -> int:
    """What wounding ``target`` costs the computer in return by the skills it has (反馈 takes a card of the computer's
    equipment where there is one)."""
    price = sum(cost for skill, cost in _WOUNDING.items() if _has(target, skill))
    if _has(target, "fankui") and own.equipment_card_ids:
        price += 6
    return price


def _strengthens_a_kill(view: ObservationView, own: ObservedPlayer, beliefs, actions: tuple[GameAction, ...]) -> bool:
    """Whether a 杀 of the hand would be played while a drink lasts: one of the seat's actions that plays a 杀 it
    holds, worth more than nothing at the seat it names (the plain 杀 at a 藤甲, or one every reachable seat on the
    computer's own side could dodge into, is never played -- and a drunk seat with no 杀 to follow has thrown the
    【酒】 away).  Where the seat's actions are not given, any 杀 of the hand does.  A 杀 a skill lends its kind is
    not looked for."""
    held = own.own_hand_card_ids or ()
    if not actions:
        return any((definition := _visible_definition(card_id)) is not None and is_kill_kind(definition.kind_id)
                   for card_id in held)
    return any(other.action_id.startswith("play:kill:") and other.intent.card_id in held
               and card_score(view, other, beliefs, actions) > 0 for other in actions)


def _kill_score(view, own, target, beliefs, action) -> int:
    definition = _visible_definition(action.intent.card_id)
    return kill_value(view, own, target, beliefs, _colour(action),
                      KILL_NATURE.get(definition.kind_id, "normal") if definition is not None else "normal")


def kill_value(view, own: ObservedPlayer, target: ObservedPlayer, beliefs, colour: str | None,
               nature: str = "normal") -> int:
    """What a 杀 of ``colour`` (None: one that has none -- 丈八蛇矛 of a red and a black card) and of the
    ``nature`` of its damage is worth at the seat.  NEVER where it would be spent for nothing (black at a 仁王盾,
    plain at a 藤甲), DECLINED where the seat is on the computer's side.  A skill that lends a card the kind of a
    杀 asks this (``ai_skills``)."""
    mine = _public_equipment(own)
    worn = _public_equipment(target)
    if "renwang_shield" in worn and "qinggang_sword" not in mine and colour == "black":
        return NEVER                                 # the card would be spent for nothing
    if "tengjia" in worn and "qinggang_sword" not in mine and nature == "normal":
        return NEVER                                 # the vine armour voids a plain 杀
    score = _harm_score(view, own, target, beliefs, 60, damage=True)
    if score is None:
        return DECLINED
    if "bagua_formation" in worn and "qinggang_sword" not in mine:
        score -= 20                                  # half the 杀 are judged away
    if "tengjia" in worn and "qinggang_sword" not in mine and nature == "fire":
        score += 20                                  # the vine armour takes one more of fire
    if target.hp <= 1:
        score += _kill_prize(view, own, target, beliefs, _side(view, own, target, beliefs))
    return score


def _duel_win_chance(kills: int, hand_count: int) -> float:
    """How likely the seat that is named -- it has ``hand_count`` cards and has to play 杀 first -- holds no more
    杀 than the ``kills`` the computer holds: it plays first, so it runs out first then and takes the damage."""
    return sum(comb(hand_count, drawn) * _KILL_IN_HAND ** drawn * (1 - _KILL_IN_HAND) ** (hand_count - drawn)
               for drawn in range(min(kills, hand_count) + 1))


def _duel_score(view, own, target, beliefs, action, *, depth: bool) -> int:
    """The simple computer duels whoever is worth hurting.  The others weigh the 杀 they hold against the cards the
    seat named holds: by how likely the duel is won -- nothing at two in ten (the computer would take the damage
    four times in five and give up its cards for it), as much as a 杀 at seven in ten, as much as a 桃 when it cannot
    be lost."""
    depth_score = 0 if depth else 46
    score = _harm_score(view, own, target, beliefs, depth_score, damage=True, lethal=target.hp <= 1,
                        first=not depth)
    if score is None:
        return DECLINED
    won = _duel_win_chance(_kills_left(own, action.intent.card_id), target.hand_count)
    if own.hp <= 1 and won < 0.8:
        return DECLINED                              # a duel lost at one vigour is the game
    if not depth:
        return score
    score += round(_goes_first(view, own, target, beliefs, 25) * won)   # by the chance the blow is struck
    score += round((36 + round((won - 0.5) * 115)) * (1 - _side(view, own, target, beliefs)))
    if _has(target, "wushuang"):
        score -= 15                                  # two 杀 for every one of the computer's turns
    return _or_declined(score)


def _kills_left(own: ObservedPlayer, card_id: str) -> int:
    """The cards of the computer's hand that stand for a 杀, the card of the duel excepted: a 杀, a red card with
    武圣, a 闪 with 龙胆."""
    wusheng, longdan = _has(own, "wusheng"), _has(own, "longdan")
    left = 0
    for other_id in own.own_hand_card_ids or ():
        if other_id == card_id:
            continue
        definition = _visible_definition(other_id)
        if definition is None:
            continue
        if (is_kill_kind(definition.kind_id) or (wusheng and definition.suit.value in {"hearts", "diamonds"})
                or (longdan and definition.kind_id == "shan")):
            left += 1
    return left


def _spoil_score(view, own, target, beliefs, base: int, action: GameAction, actions=()) -> int:
    """过河拆桥 and 顺手牵羊: what there is to break or to take.  A seat on the computer's side is helped only out
    of a 乐不思蜀, a 闪电 or a 兵粮寸断.  A seat against the computer that holds nothing else is left alone: the
    only thing to break there is the trick that hurts it (until 2026-12-29 the card was played and the area prompt
    then named the judgement area -- a rebel's 乐不思蜀 was taken off it 160 times in four hundred games)."""
    with_me = _side(view, own, target, beliefs)
    judgement = judgment_kinds(target)
    if with_me > 0.5:
        return 40 if judgement & _DELAYED_HARMFUL else DECLINED
    if not is_against(view, own, target, beliefs):
        return DECLINED
    worn = _kinds(target.equipment_card_ids)
    if not worn and not target.hand_count and judgement and judgement <= _DELAYED_HARMFUL:
        return DECLINED
    spoil = 8 * len(worn & _ARMOURS) + 4 * len(worn - _ARMOURS) + 6 * len(judgement - _DELAYED_HARMFUL)
    if worn & _ARMOURS and any(_is_an_attack_at(other, target.player_id) for other in actions if other is not action):
        spoil += 12                                   # the armour goes first: it would judge the 杀 away
    score = round((base + _seat_value(target) * 0.6 + spoil + min(6, 2 * target.hand_count)) * (1 - with_me))
    if own.identity == "rebel":                     # the lord where the rebels rush him, else the loyalist made out
        score += _goes_first(view, own, target, beliefs, 12)
    return score


_ATTACK_IDS = ("play:kill:", "skill:wusheng:", "skill:longdan:", "skill:serpent_spear:")


def _is_an_attack_at(action: GameAction, player_id: str) -> bool:
    """Whether the action is a 杀 at the seat (a card, or one a skill lends)."""
    return action.action_id.startswith(_ATTACK_IDS) and action.intent.target_ids == (player_id,)


def _borrow_score(view, own, wielder: ObservedPlayer, victim: ObservedPlayer, beliefs) -> int:
    """借刀杀人: the seat with the weapon is made to 杀 the other one, or to hand the weapon over.  The wielder is
    not on the computer's side, and the victim neither -- better still where the two are known to be on one side.
    Where the victim is the computer itself (a duel), the card is a gamble on the wielder holding no 杀: the fewer
    cards it holds and the more the computer can dodge, the better."""
    if not is_against(view, own, wielder, beliefs):
        return DECLINED
    if victim.player_id == own.player_id:
        # the wielder either spends a 杀 on the computer now or hands its weapon over: worth it where it holds none
        # (the fewer cards, the likelier), or where the computer can dodge what it holds
        dodges = sum(1 for card_id in own.own_hand_card_ids or () if card_id in _of_kind("shan"))
        return _or_declined(round(60 * (_no_kill(wielder) - 0.45)) + (25 if dodges else 0))
    if not is_against(view, own, victim, beliefs):
        return DECLINED
    weapon = _worn_in_slot(wielder, "weapon")
    # the wielder is made to hit one of its own, or to hand its weapon over
    return 40 + _WEAPON_WORTH.get(weapon, 4) // 2 + (8 if _known_allies(wielder.identity, victim.identity) else 0)


def _table_units(view, own, beliefs, weight, *, harm: bool = False, counts=lambda player: True, wound=None) -> float:
    """How much the rest of the table, the computer excepted, is worth to the computer in seats, for a card that
    takes every seat the same way: what it does to a seat on the computer's side counts for it, to one against it
    against (by what is believed), each weighed by how much the card does there (``weight``).  ``harm`` for a card
    that hurts (南蛮入侵: a seat against the computer counts for it) -- else the card helps.  Only seats ``counts``
    says are taken.  ``wound`` says how likely the card wounds each seat (``_no_kill``, ``_no_dodge``): what it
    takes off a seat on the computer's side that can hardly answer is counted half as much again -- the lord's side
    does not sweep the table to wound two rebels and its own lord.  The lord is on the turncoat's side here, while
    a rebel lives: his fall is its loss as much (the turncoat's side is 0.5, which weighs nothing: a turncoat swept
    the lord with its 南蛮入侵 five times in eight games)."""
    units = 0.0
    for player in view.players:
        if player.player_id == own.player_id or not player.alive or not counts(player):
            continue
        with_me = _sweep_side(view, own, player, beliefs)
        sore = 1.5 if harm and with_me > 0.5 and wound is not None and wound(player) >= 0.5 else 1.0
        units += (2 * with_me - 1) * weight(player) * (-1 if harm else 1) * sore     # a seat half on each side weighs nothing
    return units


LIGHTNING_HITS = 25 / 160
"""The share of the deck whose card ends a 闪电 on the seat that judges it: a spade from 2 to 9 (25 of the 160 cards
since the 军争 deck joined; a pack on lays 4 more in -- 29 of 180, this prior is half a point shy there)."""

DEATH_BY_IT = 36
"""What a seat's death by the 闪电 is worth over the three vigour, where it has three or less: its last vigour is
worth more than the rest (``ai_answers.LIFE``), and a game is lost by a side and not by a seat (``A_SEAT`` is 30:
this is a little under the two, the seat may yet be brought back)."""


def _lightning_shares(count: int) -> tuple[float, ...]:
    """How the 闪电 ends on each seat, the one that laid it first and the turns' order after: the card is judged on
    each in turn and goes on where the judgement is no spade from 2 to 9."""
    weights = [(1 - LIGHTNING_HITS) ** step for step in range(count)]
    total = sum(weights)
    return tuple(weight / total for weight in weights)


def _lightning_score(view, own, beliefs, simple: bool) -> int:
    """闪电: three vigour off the seat whose judgement ends it -- the computer's own first, then going round with the
    turns.  Worth what those three are to the computer on each seat, each by the share ``_lightning_shares`` gives it
    (the user's rule of 2026-12-29: a card's effect is good or bad by whom it lands on): what it takes off a seat on
    the computer's side counts against, off one against it for it, by how surely the seat is believed of either; a
    turncoat counts the lord as its own, the side it goes for now as against it and the others as nothing.  A seat
    at three vigour or less may die of it (``DEATH_BY_IT``; the lord's death the game, ``THE_GAME``).  Until
    2026-12-29 the card was worth 24 to whoever had four vigour in a five-player game, whoever else it might fall
    on."""
    from pokeshark.engine.ai_answers import LIFE          # here lazily, as this module is: ai_answers is loaded first

    if view.mode_id != "five_player_identity" and view.mode_id != "eight_player_identity":
        return DECLINED
    living = sorted((player for player in view.players if player.alive),
                    key=lambda player: (player.seat_index - own.seat_index) % len(view.players))
    hunted = turncoat_hunts(view, beliefs)
    total = 0.0
    for player, share in zip(living, _lightning_shares(len(living))):
        if player.player_id == own.player_id:
            with_me = 1.0
        elif own.identity == "turncoat":
            believed = beliefs.get(player.player_id, {})
            if player.identity == "lord":
                with_me = 1.0 if _a_rebel_lives(view) else 0.0        # his fall is the turncoat's loss while a rebel lives
            else:
                with_me = 0.0 if sum(believed.get(role, 0.0) for role in hunted) >= HALF else 0.5
        else:
            with_me = _sweep_side(view, own, player, beliefs)
        worth = 3 * HEAL_OF_ONE + (DEATH_BY_IT if player.hp <= 3 else 0)
        if player.hp <= 3 and player.identity == "lord" and own.identity != "turncoat":
            worth += THE_GAME
        total += share * worth * (1 - 2 * with_me)
    return round(total) if total > 0 else DECLINED


def _sweep_side(view, own, player, beliefs) -> float:
    """How likely a seat is on the computer's side to a card that takes the whole table: as ``_side``, but the lord is
    the turncoat's own while a rebel lives (his fall is its loss as much)."""
    if own.identity == "turncoat" and player.identity == "lord" and _a_rebel_lives(view):
        return 1.0
    return _side(view, own, player, beliefs)


def _sweep_kills_a_friend(view, own, beliefs, wound) -> bool:
    """Whether a sweep that wounds every other seat would fall on a seat on the computer's side that can hardly answer
    and is near its end: one believed on it more than not, at ``FRIEND_AT_RISK`` vigour or less, with no answer more
    likely than ``FRIEND_MAY_DIE``.  The lord is such a seat to the turncoat too while a rebel lives (``_sweep_side``)."""
    return any(player.alive and player.player_id != own.player_id and _sweep_side(view, own, player, beliefs) > 0.5
               and player.hp <= FRIEND_AT_RISK and wound(player) >= FRIEND_MAY_DIE for player in view.players)


def _slot(kind_id: str) -> str:
    return CARD_KIND_BY_ID[kind_id].subtype or kind_id


def _equip_score(view, own, kind_id: str, beliefs) -> int:
    """Equipping a card: what having it on is worth here, less what it pushes out of its slot."""
    kind = CARD_KIND_BY_ID.get(kind_id)
    if kind is None or kind.category is not CardCategory.EQUIPMENT:
        return 0
    worth = _equipment_worth(view, own, kind_id, beliefs)
    replaced = _worn_in_slot(own, _slot(kind_id))
    if replaced is not None:
        worth -= _equipment_worth(view, own, replaced, beliefs) - 3
        if _has(own, "xiaoji"):                      # 枭姬 (孙尚香) draws two cards as she loses an equipment
            worth += 12
    return worth


def _equipment_worth(view, own, kind_id: str, beliefs) -> int:
    """What an equipment card does for the one wearing it, here."""
    if kind_id in _ARMOURS:
        return 30 if kind_id == "bagua_formation" else 26
    if kind_id in _HORSES_PLUS:
        return 24
    distances = dict(view.distances_from_viewer)
    far = [player for player in view.players
           if player.alive and _enemy(view, own, player, beliefs) and distances.get(player.player_id, 1) > 1]
    if kind_id in _HORSES_MINUS:
        return 3 + 8 * len(far)
    worth = 16 + _WEAPON_WORTH.get(kind_id, 4)
    if _WEAPON_RANGE.get(kind_id, 1) >= 2 and far:
        worth += 6                                   # someone to reach that a reach of one does not
    if kind_id == "crossbow":
        worth += 2 * min(4, sum(1 for card_id in own.own_hand_card_ids or ()
                                if (definition := _visible_definition(card_id)) and is_kill_kind(definition.kind_id)))
    if kind_id == "qinggang_sword":
        worth += 8 * any(_kinds(player.equipment_card_ids) & _ARMOURS for player in view.players
                         if player.alive and _enemy(view, own, player, beliefs))
    return worth


KEPT_WORTH = {
    "tao": 10, "shan": 9, "negate": 8, "draw_two": 8, "indulgence": 7, "duel": 6.5, "steal": 6.5, "dismantle": 6,
    "sha": 6, "bagua_formation": 9.5, "renwang_shield": 9, "qinggang_sword": 6, "crossbow": 5.5,
    "jueying": 5.5, "dilu": 5.5, "zhuahuangfeidian": 5.5, "barbarians": 5, "arrows": 5,
    "double_swords": 4.5, "frost_sword": 4.5, "qinglong_blade": 4.5, "serpent_spear": 4.5, "axe": 4.5,
    "halberd": 4.5, "kirin_bow": 4, "chitu": 4, "dayuan": 4, "zixing": 4,
    "harvest": 3.5, "peach_garden": 3, "borrow_sword": 2.5, "lightning": 1,
    "sha_fire": 6, "sha_thunder": 6, "jiu": 5.5,             # the 军争 basics: a 杀 of another nature, the drink
    "bingliang": 6.5, "fire_attack": 4.5, "iron_chain": 3,   # the 军争 tricks
    "guzhu_dao": 4, "zhuque_fan": 3.5,                       # the 军争 weapons kept in hand
    "baiyin_lion": 9, "tengjia": 8.5,                        # the 军争 armours: the cap and the nullity
    "hualiu": 5.5,                                           # the 军争 horse
    # the pack 万象天境 (2026-12-23; in the deck only where the pack is on): a hazard and an aura are worth as a trick
    # that names one seat -- what they do is ``ai_environment``'s to say --, a weather and a terrain as any trick of the
    # middle (worth what the table lets them be used for), and the tricks little: without what they take off or the
    # seat they serve they do nothing (the four auras that serve their holder and 治愈铃声 as a trick since 2027-01-03)
    "spikes": 5, "toxic_spikes": 5, "stealth_rock": 4, "sticky_web": 3.5,
    "mist": 4.5, "safeguard": 4.5, "haze": 3.5,
    "tailwind": 4, "aqua_ring": 4, "light_screen": 4, "reflect": 4,
    "sunny_day": 3, "rain_dance": 3, "sandstorm": 3, "snowscape": 3,
    "electric_terrain": 3, "grassy_terrain": 3, "psychic_terrain": 3, "misty_terrain": 3,
    "rapid_spin": 2, "defog": 2.5, "heal_bell": 2.5, "substitute": 3,
}
"""What a card is worth to whoever holds it, by its kind (anything else: 3): what the computer takes when it may
choose a card it can see, and what it takes away first."""


def worth_taking(card_id) -> float:
    definition = _visible_definition(card_id)
    return KEPT_WORTH.get(definition.kind_id, 3) if definition else 0


def area_worth_most(target: ObservedPlayer | None, offered: dict[str, str], with_me: float) -> str | None:
    """Which of a seat's areas the computer names with a 过河拆桥 or a 顺手牵羊 (``offered``: the areas the request
    offers, by their names).  On its own side, only the judgement area comes into question -- the computer names a
    seat on its side to take a 乐不思蜀 or a 闪电 off it.  On another side, what lies open and known is taken before
    a card of the hand that is not seen."""
    if target is None:
        return None
    if with_me >= 0.5:
        return offered.get("judgment")
    return offered.get("equipment") or offered.get("hand") or offered.get("judgment")
