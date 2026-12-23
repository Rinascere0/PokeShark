"""玛机雅娜 (magearna)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jiqiao(Skill):
    """机巧: 出牌阶段，你可额外使用X张【杀】；你的回合内前Y次使用【杀】时，你可摸一张牌。
    （X、Y初始均为1）

    X and Y are the skill's parameters (``parameter``/``grow_parameter``, the draft's 永久 growth: they
    outlive the turn and the game's phases; 魂心 grows them)."""

    id = "jiqiao"

    def mod_kill_limit(self, g, ev) -> int:
        return int(ev.value) + g.parameter(ev.player, "jiqiao_x", default=1) if ev.player == ev.who else ev.value

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not is_kill_kind(ev.kind) or ev.how != "use" or not ev.cards or g.finished:
            return
        if g.times_used(ev.who, "jiqiao_draw", "turn") >= g.parameter(ev.who, "jiqiao_y", default=1):
            return
        g.count_use(ev.who, "jiqiao_draw", "turn")
        if not (yield from g.ask_yes(self, ev.who, "回合内使用【杀】；可摸一张牌。")):
            return
        g.say(self, ev.who, "机巧摸一张牌")
        yield from g.draw(ev.who, 1, self.name)


@register
class Hunxin(Skill):
    """魂心: 当你杀死一名其他角色后，你可令【机巧】的X或Y永久+1。

    A kill is heard where the damage is dealt: the target has died of it (the dying and the rescue have
    run by then)."""

    id = "hunxin"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or g.alive(ev.target) or g.finished:
            return
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="grow"), self.name,
                                     "杀死了一名角色；【机巧】的哪一项永久+1？",
                                     (("x", "X：出牌阶段可额外使用的【杀】+1", "x"), ("y", "Y：回合内摸牌的【杀】次数+1", "y")),
                                     pick="x")
        if taken == "x":
            grown = g.grow_parameter(ev.who, "jiqiao_x", 1)
            g.say(self, ev.who, f"魂心：机巧的X成长为{grown}")
        elif taken == "y":
            grown = g.grow_parameter(ev.who, "jiqiao_y", 1)
            g.say(self, ev.who, f"魂心：机巧的Y成长为{grown}")
