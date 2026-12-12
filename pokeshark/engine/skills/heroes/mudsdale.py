"""重泥挽马 (mudsdale)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

MUD = "mud"


def sync_mud(g, player_id: str) -> None:
    """The hero has 坚岩 while it holds 泥, and not otherwise."""
    if g.pile(player_id, MUD):
        g.gain(player_id, "jianyan")
    else:
        g.lose(player_id, "jianyan")


@register
class Mali(Skill):
    """马力: 限定技，回合开始阶段，你可以弃置所有【泥】（至少一张），并对至多为弃置数量的角色造成一点伤害。"""

    id = "mali"
    kind = "limited"
    order = -1                 # before 耐力 hands its 泥 over: there is something left to discard
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        mud = g.pile(ev.who, MUD)
        if not mud or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, f"回合开始阶段，可以弃置{len(mud)}张【泥】，对至多{len(mud)}名角色各造成1点伤害。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, f"弃置{len(mud)}张【泥】", mud)
        yield from g.discard(mud)
        if g.finished:
            return
        chosen = yield from g.ask_seats(ev.who, f"{self.id}:targets", self.name, f"对至多{len(mud)}名其他角色各造成1点伤害。",
                                        g.seats(others_of=ev.who), least=1, most=len(mud), pick="enemy")
        for seat in chosen:
            if g.finished or not g.alive(seat):
                continue
            yield from g.damage(ev.who, seat, 1, skill=self)
        sync_mud(g, ev.who)


@register
class Naili(Skill):
    """耐力: 当你受到伤害时，你可以摸一张牌，并将一张牌置于武将牌上方，称为【泥】。回合开始阶段，你须将所有
    【泥】交给任意一名角色或弃置。当你拥有【泥】时，你获得【坚岩】。"""

    id = "naili"

    def on_damaged(self, g, ev) -> AnyGenerator:
        if not (yield from g.ask_yes(self, ev.who, "受到伤害后，可以摸一张牌，并将一张牌置于武将牌上方，称为【泥】。")):
            return
        g.say(self, ev.who, "摸一张牌")
        yield from g.draw(ev.who, 1, self.name)
        if g.finished:
            return
        mine = g.areas(ev.who)
        if not mine:
            return
        put = yield from g.ask_cards(ev.who, f"{self.id}:put", self.name, "将一张牌置于武将牌上方，称为【泥】。", mine,
                                     category="put", pick="least")
        yield from g.put(self, ev.who, MUD, put)
        sync_mud(g, ev.who)

    def on_preparation(self, g, ev) -> AnyGenerator:
        mud = g.pile(ev.who, MUD)
        if not mud:
            return
        others = g.seats(others_of=ev.who)
        choices = (("discard", "弃置所有【泥】", "discard"),) + tuple(
            (f"target:{seat}", f"交给{g.name(seat)}", "target") for seat in others)
        taken = yield from g.ask_one(ev.who, f"{self.id}:give", self.name, "回合开始阶段，须将所有【泥】交给一名其他角色或弃置。",
                                     choices, pick="ally")
        if taken.startswith("target:") and g.alive(taken[7:]):
            g.say(self, ev.who, f"将{len(mud)}张【泥】交给{g.name(taken[7:])}", mud)
            yield from g.to_pile(taken[7:], MUD, mud)
        else:
            g.say(self, ev.who, f"弃置{len(mud)}张【泥】", mud)
            yield from g.discard(mud)
        sync_mud(g, ev.who)


@register
class Jianyan(Skill):
    """坚岩 (had while its hero holds 泥): 锁定技，当你受到不大于【泥】的数量的伤害时，防止之。"""

    id = "jianyan"
    kind = "locked"

    def is_damage_prevented(self, g, ev) -> bool:
        if ev.target != ev.who or ev.amount > len(g.pile(ev.who, MUD)):
            return False
        return g.applies(self, ev.who, ev.source)
