"""君主蛇 (serperior)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

NOT_A_LOSS = ("used", "played", "shown")
"""How a card left that is not losing it for 孤僻: used, played, or shown and taken back."""


@register
class Gupi(Skill):
    """孤僻: 锁定技，回合外，每当你获得一张牌，你须立即弃置两张牌；每当你不因使用或打出而失去一张牌时，
    你立即摸两张牌。当你以此法摸牌或弃牌时，此技能无效。"""

    id = "gupi"
    kind = "locked"

    def on_cards_obtained(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who):
            return
        mine = g.areas(ev.who)
        if not mine:
            return
        count = min(2, len(mine))
        lost = yield from g.ask_cards(ev.who, f"{self.id}:discard", self.name, f"回合外获得了牌；须弃置{count}张牌。", mine,
                                      least=count, most=count, category="discard", pick="least")
        g.say(self, ev.who, f"回合外获得牌，弃置{count}张牌")
        yield from g.discard_of(ev.who, lost)

    def on_card_left(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who) or ev.how in NOT_A_LOSS:
            return
        g.say(self, ev.who, f"失去{g.named(ev.cards)}，摸两张牌")
        yield from g.draw(ev.who, 2, self.name)
