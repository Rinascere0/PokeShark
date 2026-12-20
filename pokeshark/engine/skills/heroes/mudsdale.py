"""重泥挽马 (mudsdale)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

MUD = "mud"


@register
class Mali(Skill):
    """马力: 限定技，准备阶段，你可弃置全部【泥】（至少一张），对至多等量的其他角色各造成1点伤害。"""

    id = "mali"
    kind = "limited"
    order = -1                 # at the preparation, before 耐力 hands the rest over at its end
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        mud = g.pile(ev.who, MUD)
        if not mud or g.spent(ev.who, self.id):
            return
        chosen = yield from g.ask_seats(ev.who, f"{self.id}:targets", self.name,
                                        f"准备阶段，可以弃置{len(mud)}张【泥】，对至多{len(mud)}名其他角色各造成1点伤害。",
                                        g.seats(others_of=ev.who), least=1, most=len(mud), pick="enemy",
                                        optional=True, want=True)
        if not chosen:
            return                                      # 不发动: the mud stays and the skill is not spent
        g.awaken(ev.who, self)
        g.say(self, ev.who, f"弃置{len(mud)}张【泥】", mud)
        yield from g.discard(mud)
        if g.finished:
            return
        for seat in chosen:
            if g.finished or not g.alive(seat):
                continue
            yield from g.damage(ev.who, seat, 1, skill=self)


@register
class Naili(Skill):
    """耐力: 受到伤害后，你可摸一张牌，再将一张手牌置为【泥】。将受到伤害时，可弃置等同于伤害值的【泥】
    防止之。准备阶段结束时，将剩余【泥】交给一名角色或弃置。"""

    id = "naili"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.prevented or int(ev.amount) <= 0:
            return
        mud = g.pile(ev.who, MUD)
        if len(mud) < int(ev.amount):
            return
        if not (yield from g.ask_yes(self, ev.who, f"将受到{ev.amount}点伤害，可以弃置{int(ev.amount)}张【泥】防止之。")):
            return
        g.say(self, ev.who, f"弃置{int(ev.amount)}张【泥】，防止这次伤害", mud[:int(ev.amount)])
        yield from g.discard(mud[:int(ev.amount)])
        ev.prevented = True

    def on_damaged(self, g, ev) -> AnyGenerator:
        if not (yield from g.ask_yes(self, ev.who, "受到伤害后，可以摸一张牌，再将一张手牌置为【泥】。")):
            return
        g.say(self, ev.who, "摸一张牌")
        yield from g.draw(ev.who, 1, self.name)
        if g.finished:
            return
        mine = g.hand(ev.who)
        if not mine:
            return
        put = yield from g.ask_cards(ev.who, f"{self.id}:put", self.name, "将一张手牌置为【泥】。", mine,
                                     category="put", pick="least")
        yield from g.put(self, ev.who, MUD, put)

    def on_preparation(self, g, ev) -> AnyGenerator:
        mud = g.pile(ev.who, MUD)
        if not mud:
            return
        others = g.seats(others_of=ev.who)
        choices = (("discard", "弃置所有【泥】", "discard"),) + tuple(
            (f"target:{seat}", f"交给{g.name(seat)}", "target") for seat in others)
        taken = yield from g.ask_one(ev.who, f"{self.id}:give", self.name, "准备阶段结束时，将剩余【泥】交给一名角色或弃置。",
                                     choices, pick="ally")
        if taken.startswith("target:") and g.alive(taken[7:]):
            g.say(self, ev.who, f"将{len(mud)}张【泥】交给{g.name(taken[7:])}", mud)
            yield from g.to_pile(taken[7:], MUD, mud)
        else:
            g.say(self, ev.who, f"弃置{len(mud)}张【泥】", mud)
            yield from g.discard(mud)
