"""大狼犬 (mightyena)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Zhanhou(Skill):
    """战吼: 出牌阶段开始时，你可弃置一张牌，令本阶段下一次造成的伤害+1。"""

    id = "zhanhou"

    def on_play_started(self, g, ev) -> AnyGenerator:
        if not g.areas(ev.who):                # only= this one seat: ev.who is its owner already
            return
        if not (yield from g.ask_yes(self, ev.who, "出牌阶段开始时，可以弃置一张牌，令本阶段下一次造成的伤害+1。")):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name, "弃置一张牌。", g.areas(ev.who),
                                      category="discard", pick="least")
        if not lost:
            return
        yield from g.discard_of(ev.who, lost, self)
        g.set_flag(ev.who, "zhanhou", True, until="play")
        g.say(self, ev.who, "弃置一张牌，本阶段下一次造成的伤害+1")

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
    """贪婪: 对其他角色造成伤害后，你摸等同于伤害值的牌（每回合至多两张）。"""

    id = "tanlan"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        left = 2 - g.times_used(ev.who, self.id, "turn")
        amount = min(int(ev.amount), max(0, left))
        if ev.target == ev.who or amount <= 0:
            return
        for _ in range(amount):                            # the cap counts cards, so each one counts
            g.count_use(ev.who, self.id, "turn")
        g.say(self, ev.who, f"造成了{ev.amount}点伤害，摸{amount}张牌")
        yield from g.draw(ev.who, amount, self.name)
