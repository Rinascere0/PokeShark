"""恰雷姆 (medicham)."""

from __future__ import annotations

from pokeshark.engine.skills import Skill, register


@register
class Mingxiang(Skill):
    """冥想: 锁定技，当你于每回合第一次造成或受到伤害时，你须将武将牌翻面。当你的武将牌为正面时，你使用
    【杀】造成伤害+1；为反面时，每回合受到的第一次伤害-1。"""

    id = "mingxiang"
    kind = "locked"

    def _first(self, g, ev, which: str) -> bool:
        """Whether this is the first damage of the turn that the hero dealt or took -- the first of either turns
        the card over, and each is counted for itself (``which``: ``dealt`` or ``taken``)."""
        turn = g.state.turn_number
        first = (g.flag(ev.who, "mingxiang_dealt") != turn and g.flag(ev.who, "mingxiang_taken") != turn)
        g.set_flag(ev.who, f"mingxiang_{which}", turn, until="turn")
        return first

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who and self._first(g, ev, "dealt"):
            g.turn_over(ev.who)

    def on_damaged(self, g, ev) -> None:
        if self._first(g, ev, "taken"):
            g.turn_over(ev.who)

    def mod_damage_amount(self, g, ev) -> int:
        if ev.target == ev.source:
            return ev.value
        if (ev.source == ev.who and ev.kind == "sha" and not g.is_turned_over(ev.who)
                and g.applies(self, ev.who, ev.target)):
            return int(ev.value) + 1
        if (ev.target == ev.who and g.is_turned_over(ev.who)
                and g.flag(ev.who, "mingxiang_taken") != g.state.turn_number
                and g.applies(self, ev.who, ev.source)):
            return max(0, int(ev.value) - 1)
        return ev.value
