"""The words of the standard theme for what the rules name by identifier: the kinds of damage
and the reasons to answer with a Kill.  A kind the tables do not know prints as its identifier."""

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
}

KILL_REASON_LABELS = {
    "duel": "决斗",
    "barbarians": "南蛮入侵",
    "borrow_sword": "借刀杀人",
}


def damage_kind_label(kind: str) -> str:
    """The word for a kind of damage; one the table does not have stands for itself."""
    return DAMAGE_KIND_LABELS.get(kind, kind)


def kill_reason_label(reason: str) -> str:
    """The word for why a Kill is asked for; one the table does not have stands for itself."""
    return KILL_REASON_LABELS.get(reason, reason)
