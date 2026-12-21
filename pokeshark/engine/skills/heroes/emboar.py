"""炎武王 (emboar)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Fanquan(Skill):
    """返拳: 每回合限一次，受到其他角色的【杀】造成的伤害后，你可视为对来源使用【决斗】。"""

    id = "fanquan"
    offensive = True

    def on_damaged(self, g, ev) -> AnyGenerator:
        if (ev.kind != "sha" or ev.source in (None, ev.who) or not g.alive(ev.source)
                or g.times_used(ev.who, self.id, "turn")):
            return
        if not (yield from g.ask_yes(self, ev.who, f"受到{g.name(ev.source)}的【杀】造成的伤害；可以视为对其使用一张【决斗】。")):
            return
        g.count_use(ev.who, self.id, "turn")
        if g.finished or not g.alive(ev.source) or not g.alive(ev.who):
            return
        yield from g.use_as(ev.who, "duel", (), (ev.source,), skill=self)


@register
class Shuangren(Skill):
    """双刃: 每当你使用【决斗】指定目标后，你可与目标进行一次拼点，点数较小者因此【决斗】受到的伤害+1。"""

    id = "shuangren"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "duel" or not ev.cards or not g.hand(ev.target):
            return
        mine, theirs = yield from g.pindian(ev.who, ev.target, self, self.name,
                                            f"可以与{g.name(ev.target)}拼点，点数较小者因此【决斗】受到的伤害+1。",
                                            optional=True, word="不拼点")
        if not mine or not theirs:
            return
        points = (g.card_point(mine), g.card_point(theirs))
        loser = ev.target if points[0] > points[1] else ev.who if points[1] > points[0] else None
        if loser is not None:
            g.say(self, ev.who, f"{g.name(loser)}拼点较小，因此【决斗】受到的伤害+1")
            g.set_flag(ev.who, "shuangren", (ev.cards[0], loser), until="turn")
        if points[0] > points[1]:
            g.say(self, ev.who, "拼点赢了，摸一张牌")
            yield from g.draw(ev.who, 1, self.name)

    def mod_damage_amount(self, g, ev) -> int:
        aimed = g.flag(ev.who, "shuangren")
        if aimed and ev.kind == "duel" and ev.cards == (aimed[0],) and ev.target == aimed[1]:
            return int(ev.value) + 1
        return ev.value
