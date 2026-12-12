"""炎武王 (emboar)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Fanquan(Skill):
    """返拳: 每当你受到【杀】造成的伤害时，结算后，你可以弃一张牌并视为对伤害来源使用一张【决斗】。"""

    id = "fanquan"
    offensive = True

    def on_damaged(self, g, ev) -> AnyGenerator:
        if (ev.kind != "sha" or ev.source in (None, ev.who) or not g.alive(ev.source)
                or not g.areas(ev.who)):
            return
        if not (yield from g.ask_yes(self, ev.who, f"受到{g.name(ev.source)}的【杀】造成的伤害；可以弃一张牌，视为对其使用一张【决斗】。")):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name, "弃一张牌。", g.areas(ev.who),
                                      category="discard", pick="least")
        yield from g.discard_of(ev.who, lost, self)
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
        if not (yield from g.ask_yes(self, ev.who, f"可以与{g.name(ev.target)}拼点，点数较小者因此【决斗】受到的伤害+1。")):
            return
        mine, theirs = yield from g.pindian(ev.who, ev.target, self, self.name, "选择一张手牌进行拼点。")
        if not mine or not theirs:
            return
        points = (g.card_point(mine), g.card_point(theirs))
        loser = ev.target if points[0] > points[1] else ev.who if points[1] > points[0] else None
        if loser is not None:
            g.say(self, ev.who, f"{g.name(loser)}拼点较小，因此【决斗】受到的伤害+1")
            g.set_flag(ev.who, "shuangren", (ev.cards[0], loser), until="turn")

    def mod_damage_amount(self, g, ev) -> int:
        aimed = g.flag(ev.who, "shuangren")
        if aimed and ev.kind == "duel" and ev.cards == (aimed[0],) and ev.target == aimed[1]:
            return int(ev.value) + 1
        return ev.value
