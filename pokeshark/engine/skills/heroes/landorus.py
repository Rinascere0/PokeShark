"""土地云 (landorus): 威吓, which marks the timid; 受惊, what the marked live under until it is spent."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Weixia(Skill):
    """威吓: 出牌阶段开始时，你可令至多两名没有【吓】的角色获得【吓】。拥有【吓】的角色获得【受惊】。

    The play phase's start is fired at the owner alone (``only=``), so ``ev.who`` is the hero and no other
    guard is needed.  The hero itself is among the seats it may mark (2026-12-17, the user's word: 威吓应该能
    选自己 -- until then only other seats were named, a ruling of 2026-12-15, stage 5); a seat that already
    holds 【吓】 is not offered again.  (2026-12-17, the user's word: the timing was the preparation until
    today; at the start of the play phase the mark is laid where the blows of the turn are chosen from.)"""

    id = "weixia"
    offensive = True

    def on_play_started(self, g, ev) -> AnyGenerator:
        if g.finished or not g.alive(ev.who):
            return
        targets = tuple(seat for seat in g.seats()
                        if g.alive(seat) and not g.in_state(seat, "scare"))
        if not targets:
            return
        if not (yield from g.ask_yes(self, ev.who, "可令至多两名没有【吓】的角色获得【吓】。")):
            return
        seats = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                       "至多两名没有【吓】的角色。", targets, least=0, most=2, pick="enemy")
        for seat in seats:
            g.set_state(seat, "scare", True)
            g.say(self, ev.who, f"威吓：{g.name(seat)}获得【吓】")
            g.gain(seat, "shoujing")


@register
class Shoujing(Skill):
    """受惊: 锁定技，当你将造成伤害时，此伤害-1并移除【吓】；结束阶段，你摸一张牌并移除【吓】。

    A granted skill: it rides on holding 【吓】 and both of its effects take the mark away (and themselves
    with it).  The softening sits at ``before_damage``, where the amount is still the skills' to shape."""

    id = "shoujing"
    kind = "locked"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or not g.in_state(ev.who, "scare") or g.finished:
            return
        ev.amount = max(0, int(ev.amount) - 1)
        g.say(self, ev.who, "受惊：此伤害-1，移除【吓】")
        self._drop(g, ev.who)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not g.alive(ev.who) or not g.in_state(ev.who, "scare") or g.finished:
            return
        yield from g.draw(ev.who, 1, self.name)
        g.say(self, ev.who, "受惊：移除【吓】")
        self._drop(g, ev.who)

    def _drop(self, g, who) -> None:
        g.set_state(who, "scare", False)
        g.lose(who, "shoujing")
