"""修缮老头 (conkeldurr)."""

from __future__ import annotations

from pokeshark.engine.skills import DAMAGE_CARDS, Skill, register


@register
class Quanli(Skill):
    """全力: 锁定技，你的伤害牌均视为【杀】。你的红色【杀】造成伤害+1，黑色【杀】攻击距离+1。"""

    id = "quanli"
    kind = "locked"
    offensive = True

    def mod_card_is(self, g, ev) -> str:
        if ev.player == ev.who and ev.value in DAMAGE_CARDS and ev.value != "sha":
            return "sha"                 # every card of its hand that deals damage is a 杀
        return ev.value

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or not ev.cards or g.color(ev.cards[0]) != "red":
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) + 1

    def mod_kill_reach(self, g, ev) -> int:
        if ev.player != ev.who or ev.card is None or g.color(ev.card) != "black":
            return ev.value
        return int(ev.value) + 1
