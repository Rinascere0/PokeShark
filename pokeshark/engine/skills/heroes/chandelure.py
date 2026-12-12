"""水晶灯火灵 (chandelure)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Chuantou(Skill):
    """穿透: 当你使用【杀】命中后，可以视为对下一名武将使用一张【杀】。"""

    id = "chuantou"
    offensive = True

    def on_card_hit(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha" or ev.by == self.id:
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}的【杀】命中了；可以视为对下一名武将使用一张【杀】。")):
            return
        order = g.seats(ev.target, others_of=ev.who)          # the target first, then the players after it
        if len(order) > 1:
            yield from g.use_as(ev.who, "sha", (), (order[1],), skill=self)
