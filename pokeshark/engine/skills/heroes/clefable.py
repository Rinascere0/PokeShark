"""皮可西 (clefable)."""

from __future__ import annotations

from pokeshark.engine.skills import Skill, register


@register
class Tianran(Skill):
    """天然: 锁定技，其他角色对你造成的伤害固定为1，你造成的伤害固定为1。"""

    id = "tianran"
    kind = "locked"

    def mod_damage_fixed(self, g, ev) -> int:
        if ev.target == ev.source:
            return ev.value
        mine = ev.source == ev.who and ev.target != ev.who
        theirs = ev.target == ev.who and ev.source is not None
        if not (mine or theirs) or ev.value == 1:
            return ev.value
        other = ev.target if mine else ev.source
        if not g.applies(self, ev.who, other):
            return ev.value
        if theirs and "jingti" in g.skills_of(ev.source):
            return ev.value          # what 巨金怪 deals cannot be lowered (净体)
        g.say(self, ev.who, "伤害固定为1")
        return 1


@register
class Moshou(Skill):
    """魔守: 锁定技，你只能受到【杀】或【决斗】造成的伤害。"""

    id = "moshou"
    kind = "locked"

    def is_damage_prevented(self, g, ev) -> bool:
        if ev.target != ev.who or ev.kind in ("sha", "duel"):
            return False
        return g.applies(self, ev.who, ev.source)
