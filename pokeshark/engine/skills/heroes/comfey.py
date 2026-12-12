"""花疗环环 (comfey)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Yaowen(Skill):
    """妖吻: 每当你造成一点伤害时，你可以让目标选择一项：交给你一张牌，或令你回复一点体力。"""

    id = "yaowen"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        for _ in range(int(ev.amount)):
            if not g.alive(ev.target) or not g.alive(ev.who) or g.finished:
                return
            if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}造成了一点伤害；可以令其选择：交给你一张牌，或令你回复一点体力。",
                                         want=g.hp_of(ev.who) < g.max_hp_of(ev.who))):
                continue
            taken = yield from g.ask_one(ev.target, g.prompt_of(self, ev.target, step="choose"), self.name, "选择一项执行。",
                                         (("give", f"交给{g.name(ev.who)}一张牌", "give"),
                                          ("heal", f"令{g.name(ev.who)}回复一点体力", "heal")),
                                         pick="heal")
            if taken == "heal":
                yield from g.heal(ev.who, 1)
            elif g.areas(ev.target):
                given = yield from g.ask_cards(ev.target, g.prompt_of(self, ev.target, step="give"), self.name,
                                               f"交给{g.name(ev.who)}一张牌。", g.areas(ev.target), category="give", pick="least")
                yield from g.obtain(ev.who, given)
