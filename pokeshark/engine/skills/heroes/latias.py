"""拉帝亚斯 (latias)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

FOG = "fog"


def fog_of(g, player_id: str) -> int:
    return len(g.pile(player_id, FOG))


@register
class Miwu(Skill):
    """迷雾: 每当你造成伤害时，你可以摸一张牌并弃置X张牌（X为目标所持【雾】的数量），然后将一张牌置于目标
    武将牌上方，称为【雾】。目标会根据持有【雾】的数量，逐层获得以下效果：两张：计算与你的距离时始终+1；
    三张：每回合对你造成的第一次伤害-1。"""

    id = "miwu"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if not g.areas(ev.who) or not g.alive(ev.target):
            return
        owed = fog_of(g, ev.target)
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}造成了伤害；可以摸一张牌并弃置{owed}张牌，然后将一张牌置于其武将牌上方，称为【雾】。")):
            return
        yield from g.draw(ev.who, 1, self.name)
        mine = g.areas(ev.who)
        if owed and mine:
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="discard"), self.name, f"弃置{owed}张牌。",
                                          mine, least=min(owed, len(mine)), most=min(owed, len(mine)), category="discard", pick="least")
            yield from g.discard_of(ev.who, lost, self)
        if g.finished or not g.alive(ev.who) or not g.alive(ev.target) or not g.areas(ev.who):
            return
        put = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="put"), self.name,
                                     f"将一张牌置于{g.name(ev.target)}的武将牌上方，称为【雾】。", g.areas(ev.who),
                                     category="put", pick="least")
        yield from g.put(self, ev.who, FOG, put, over=ev.target)
        count = fog_of(g, ev.target)
        if count >= 3:
            g.say(self, ev.who, f"{g.name(ev.target)}持有{count}张【雾】：与你的距离始终+1，每回合对你造成的第一次伤害-1")
        elif count == 2:
            g.say(self, ev.who, f"{g.name(ev.target)}持有两张【雾】：与你的距离始终+1")

    def mod_distance(self, g, ev) -> int:
        if ev.target == ev.who and fog_of(g, ev.source) >= 2:
            return int(ev.value) + 1
        return ev.value

    def mod_damage_amount(self, g, ev) -> int:
        """The first damage of each turn that a holder of three 雾 deals the hero is less by one."""
        if (ev.target == ev.who and fog_of(g, ev.source) >= 3
                and g.flag(ev.source, "miwu_first") != g.state.turn_number):
            g.set_flag(ev.source, "miwu_first", g.state.turn_number, until="turn")
            return max(0, int(ev.value) - 1)
        return ev.value


@register
class Jinghua(Skill):
    """净化: 限定技，你可以对任意名角色选择一项：1.弃置其所有【雾】，若数量不少于3张则令其翻面，若少于3张
    则弃置其等量的牌 2.令其获得所有【雾】。"""

    id = "jinghua"
    kind = "limited"

    def ready(self, g, player_id: str) -> bool:
        return bool(g.with_pile(FOG))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        holders = [seat for seat, cards in g.with_pile(FOG)]
        while holders and not g.finished:
            choices = tuple((seat, f"{g.name(seat)}（{fog_of(g, seat)}张【雾】）", "target") for seat in holders)
            taken = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="who"), self.name,
                                         "对任意名角色选择一项；不再选择则结束。", choices, pick="first")
            if taken not in holders:
                break
            seat = taken
            holders.remove(seat)
            taken = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="what"), self.name,
                                         f"对{g.name(seat)}选择一项。",
                                         (("clear", "弃置其所有【雾】（不少于3张则翻面，少于3张则弃置等量的牌）", "clear"),
                                          ("take", "令其获得所有【雾】", "take")), pick="first")
            if taken == "clear":
                fog = g.pile(seat, FOG)
                g.say(self, player_id, f"弃置{g.name(seat)}的{len(fog)}张【雾】", fog)
                yield from g.discard(fog)
                if not g.alive(seat) or g.finished:
                    continue
                if len(fog) >= 3:
                    g.turn_over(seat)
                    continue
                mine = g.areas(seat)
                if mine:
                    lost = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="discard"), self.name,
                                                  f"弃置{len(fog)}张牌。", mine, least=min(len(fog), len(mine)),
                                                  most=min(len(fog), len(mine)), category="discard", pick="least")
                    yield from g.discard_of(seat, lost)
            else:
                others = tuple(other for other, cards in g.with_pile(FOG) if other != seat)
                if not others:
                    continue
                g.say(self, player_id, f"令{g.name(seat)}获得所有【雾】")
                for other in others:
                    yield from g.to_pile(seat, FOG, g.pile(other, FOG))
                    if other in holders:
                        holders.remove(other)
