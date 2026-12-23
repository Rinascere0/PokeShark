"""水晶灯火灵 (chandelure)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Chuantou(Skill):
    """穿透: 【杀】造成伤害后，你可视为对受伤角色相邻的一名其他角色使用同属性【杀】，无视距离且不计次数。
    同一穿透链不得重复指定角色。"""

    id = "chuantou"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha" or not g.alive(ev.target):
            return
        # the deemed kills are the skill's own doing: the timings and the queries they bring about do not come back
        # to it, so the chain is driven on here, and the nature of every link goes into its use outright
        nature = ev.nature if ev.nature != "normal" else None
        chain = (ev.target,)
        target = ev.target
        while not g.finished and g.alive(target):
            order = g.seats()
            place = order.index(target)
            around = tuple(order[(place + step) % len(order)]
                           for step in (-1, 1)
                           if order[(place + step) % len(order)] != ev.who
                           and order[(place + step) % len(order)] not in chain)
            if not around:
                return
            try:
                (chosen,) = yield from g.ask_segment(
                    self, ev.who,
                    Slot.seats(g.prompt_of(self, ev.who, step="seat"), self.name,
                               f"对{g.name(target)}的【杀】造成了伤害；可以视为对相邻的一名其他角色使用同属性【杀】。",
                               around, least=1, most=1, pick="enemy", asked={"optional": True}),
                )
            except Declined:
                return
            if not chosen or g.finished:
                return
            seat = chosen[0]
            was = g.hp_of(seat)
            yield from g.use_as(ev.who, "sha", (), (seat,), skill=self, nature=nature, counted=False)
            if g.finished or not g.alive(seat) or g.hp_of(seat) == was:
                return                          # no hurt role came of it: the chain ends here
            chain = chain + (seat,)
            target = seat


@register
class Yinhuo(Skill):
    """引火: 每回合限一次，将受到火焰伤害时，你可防止之，令下一张【杀】改为火【杀】且伤害+1。"""

    id = "yinhuo"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if (ev.target != ev.who or ev.prevented or ev.nature != "fire"
                or int(ev.amount) <= 0 or g.times_used(ev.who, self.id, "turn")):
            return
        if not (yield from g.ask_yes(self, ev.who, f"将受到{ev.amount}点火焰伤害，可以防止之，令下一张【杀】改为火【杀】且伤害+1。")):
            return
        g.say(self, ev.who, "防止之，令下一张【杀】改为火【杀】且伤害+1")
        g.count_use(ev.who, self.id, "turn")
        g.set_flag(ev.who, "yinhuo_armed", True)
        ev.prevented = True

    def on_card_committed(self, g, ev) -> AnyGenerator:
        """The next 杀 is this one, dodged or not: the fire is said on the use, and only this kill keeps it --
        the next 杀 of the phase commits after it, and clears what is left of it."""
        if ev.player != ev.who or not is_kill_kind(ev.kind):
            return
        if g.flag(ev.who, "yinhuo_armed"):
            g.set_flag(ev.who, "yinhuo_armed", None)
            g.set_flag(ev.who, "yinhuo_spent", True, until="play")
        elif g.flag(ev.who, "yinhuo_spent"):
            g.set_flag(ev.who, "yinhuo_spent", None)

    def mod_damage_nature(self, g, ev) -> str:
        if ev.source != ev.who or ev.kind != "sha" or not g.flag(ev.who, "yinhuo_spent"):
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return "fire"

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or not g.flag(ev.who, "yinhuo_spent"):
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) + 1
