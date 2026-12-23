"""The kinds of damage and the reasons a player is asked for a Kill, as identifiers.

The rules compare these.  The words printed for them are in ``pokeshark.data.words``.
"""

from enum import StrEnum


class DamageKind(StrEnum):
    """What dealt the damage: a Kill, a weapon, a trick or a skill."""

    KILL = "kill"
    AXE = "axe"
    DUEL = "duel"
    BARBARIANS = "barbarians"
    ARROWS = "arrows"
    FANJIAN = "fanjian"
    GANG_LIE = "gang_lie"
    LIGHTNING = "lightning"
    FIRE_ATTACK = "fire_attack"
    SKILL = "skill"


class KillReason(StrEnum):
    """What a player is asked to answer with a Kill."""

    DUEL = "duel"
    BARBARIANS = "barbarians"
    BORROW_SWORD = "borrow_sword"
    SACRED_SWORD = "sacred_sword"
