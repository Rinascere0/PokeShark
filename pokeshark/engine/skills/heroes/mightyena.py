"""大狼犬 (mightyena)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Zhanhou(Skill):
    """战吼: 摸牌阶段，你可以少摸一张牌，使你于下个出牌阶段造成的第一次伤害+1。"""

    id = "zhanhou"

    def on_draw_phase(self, g, ev) -> AnyGenerator:
        if ev.count <= 0 or ev.skip:
            return
        if (yield from g.ask_yes(self, ev.who, "可以少摸一张牌，于本回合出牌阶段造成的第一次伤害+1。")):
            ev.count = int(ev.count) - 1
            g.set_flag(ev.who, "zhanhou", True, until="play")
            g.say(self, ev.who, "少摸一张牌，下个出牌阶段造成的第一次伤害+1")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or not g.flag(ev.who, "zhanhou"):
            return ev.value
        return int(ev.value) + 1

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who:
            g.set_flag(ev.who, "zhanhou", None)

    def on_turn_ended(self, g, ev) -> None:
        if ev.player == ev.who:
            g.set_flag(ev.who, "zhanhou", None)


@register
class Tanlan(Skill):
    """贪婪: 每当你造成一次伤害，你摸与伤害数值等量的牌。"""

    id = "tanlan"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        g.say(self, ev.who, f"造成了{ev.amount}点伤害，摸{ev.amount}张牌")
        yield from g.draw(ev.who, int(ev.amount), self.name)
