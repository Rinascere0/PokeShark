"""The words of the standard theme for what the rules name by identifier: the kinds of damage
and the reasons to answer with a Kill, the sorts of a card and the slots of the equipment area.
A kind the tables do not know prints as its identifier."""

from __future__ import annotations


DAMAGE_KIND_LABELS = {
    "kill": "杀",
    "axe": "贯石斧",
    "duel": "决斗",
    "barbarians": "南蛮入侵",
    "arrows": "万箭齐发",
    "fanjian": "反间",
    "gang_lie": "刚烈",
    "lightning": "闪电",
    "fire_attack": "火攻",
    "skill": "技能",
    "environment": "环境",
}

KILL_REASON_LABELS = {
    "duel": "决斗",
    "barbarians": "南蛮入侵",
    "borrow_sword": "借刀杀人",
    "sacred_sword": "神剑",
}

CARD_CATEGORY_LABELS = {
    "basic": "基本牌",
    "trick": "锦囊牌",
    "equipment": "装备牌",
}
"""The three sorts of a card: what a skill names when it asks for "a sort of card" (预知, 流星)."""

EQUIPMENT_SLOT_LABELS = {
    "weapon": "武器",
    "armor": "防具",
    "horse_plus_one": "+1马",
    "horse_minus_one": "-1马",
}
"""The slots of the equipment area (戏法: which slot's card is swapped)."""


def damage_kind_label(kind: str) -> str:
    """The word for a kind of damage; one the table does not have stands for itself."""
    return DAMAGE_KIND_LABELS.get(kind, kind)


def kill_reason_label(reason: str) -> str:
    """The word for why a Kill is asked for; one the table does not have stands for itself."""
    return KILL_REASON_LABELS.get(reason, reason)
