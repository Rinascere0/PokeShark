"""路卡利欧 (lucario): 波动, 波导."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Bodong(Skill):
    """波动: 【杀】指定目标后，你可增加一名与你距离为1的目标。
    The engine fires ``kill_aimed`` where a 杀 has been committed and before it is answered; what the skill
    names goes to the seats the 杀 is answered by, in turn order with the ones it named."""

    id = "bodong"
    offensive = True

    def on_kill_aimed(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who:
            return
        seats = tuple(seat for seat in g.seats(others_of=ev.who)
                      if seat not in ev.targets and g.alive(seat) and g.distance(ev.who, seat) == 1)
        if not seats:
            return
        try:
            (seat,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="add"), self.name,
                           "可增加一名与你距离为1的目标。", seats, least=1, most=1, pick="enemy",
                           asked={"optional": True, "word": "不增加"}),
            )
        except Declined:
            return
        if seat:
            g.say(self, ev.who, f"增加{g.name(seat[0])}为目标")
            ev.extra = seat[0]


@register
class Bodao(Skill):
    """波导: 每回合限一次，当你将造成或受到伤害时，伤害来源可防止之并摸等同于伤害值的牌；若你不是伤害来源，
    你亦摸一张牌。"""

    id = "bodao"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.who not in (ev.source, ev.target) or ev.source is None or getattr(ev, "prevented", False):
            return
        if g.times_used(ev.who, self.id, "turn"):
            return
        if ev.source == ev.who:
            message = f"将对{g.name(ev.target)}造成{ev.amount}点伤害；可以防止之并摸等同于伤害值的牌。"
        else:
            message = f"{g.name(ev.who)}将受到{ev.amount}点伤害；你可以防止之并摸等同于伤害值的牌。"
        if not (yield from g.ask_yes(self, ev.source, message, want=False, as_other=(ev.source != ev.who))):
            return
        g.count_use(ev.who, self.id, "turn")
        if ev.source == ev.who:
            g.say(self, ev.who, f"防止了对{g.name(ev.target)}的伤害")
        else:
            g.say(self, ev.who, f"{g.name(ev.source)}防止了这次伤害")
        ev.prevented = True
        yield from g.draw(ev.source, int(ev.amount), self.name)
        if ev.source != ev.who and g.alive(ev.who) and not g.finished:
            yield from g.draw(ev.who, 1, self.name)
