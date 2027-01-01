"""修缮老头 (conkeldurr)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.skills import DAMAGE_CARDS, Skill, register


@register
class Quanli(Skill):
    """全力: 锁定技，手牌中的非延时伤害锦囊均视为普通【杀】。黑色【杀】无距离限制，每回合首张红色【杀】
    伤害+1。出牌阶段可额外使用一张【杀】。"""

    id = "quanli"
    kind = "locked"
    offensive = True

    def mod_card_is(self, g, ev) -> str:
        if ev.player == ev.who and ev.value in DAMAGE_CARDS and ev.value != "sha":
            return "sha"                 # every card of its hand that deals damage is a 杀
        return ev.value

    def on_card_committed(self, g, ev) -> None:
        """The first red 杀 of the turn is the one that deals one more: it is marked where it is committed.  The two
        cards of a 丈八蛇矛 stand for the 杀 together -- red where both are red, of no colour where one is red and
        one is black (2026-12-31, the user's word) -- so the whole commit is read, not its first card."""
        if (ev.player != ev.who or not is_kill_kind(ev.kind) or ev.how != "use" or not ev.cards
                or g.flag(ev.who, "quanli_red")):
            return
        if {g.color(item) for item in ev.cards} != {"red"}:
            return                      # of no colour (a mixed spear), or not red: not the raised one
        g.set_flag(ev.who, "quanli_red", ev.cards[0], until="turn")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or not ev.cards or g.flag(ev.who, "quanli_red") != ev.cards[0]:
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) + 1

    def is_kill_ignores_distance(self, g, ev) -> bool:
        return ev.player == ev.who and ev.card is not None and g.color(ev.card) == "black"

    def mod_kill_limit(self, g, ev) -> int:
        return int(ev.value) + 1 if ev.player == ev.who else ev.value
