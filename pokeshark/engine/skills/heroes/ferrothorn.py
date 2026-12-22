"""坚果哑铃 (ferrothorn)."""

from __future__ import annotations

from pokeshark.engine.segments import Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register

ZHONG = "zhong"


def holders_of(g, player_id: str) -> tuple[str, ...]:
    return tuple(seat for seat in g.seats() if g.in_state(seat, ZHONG))


@register
class Tieji(Skill):
    """铁棘: 锁定技，每回合每名来源限一次，受到其他角色造成的非反伤伤害后，若场上无你的【种】，令来源
    获得【种】；若来源拥有你的【种】，对其造成1点反伤。"""

    id = "tieci"
    kind = "locked"

    def on_damaged(self, g, ev) -> AnyGenerator:
        if ev.source in (None, ev.who) or not g.alive(ev.source) or ev.by == self.id or not g.alive(ev.who):
            return
        seen = list(g.flag(ev.who, "tieji_seen") or ())
        if g.flag(ev.who, "tieji_turn") != g.state.turn_number:
            seen = []
        if ev.source in seen:
            return
        seen.append(ev.source)
        g.set_flag(ev.who, "tieji_turn", g.state.turn_number, until="turn")
        g.set_flag(ev.who, "tieji_seen", seen, until="turn")
        if g.in_state(ev.source, ZHONG):                 # the source holds one of the hero's 【种】
            g.say(self, ev.who, f"{g.name(ev.source)}拥有【种】，反伤1点")
            yield from g.damage(ev.who, ev.source, 1, skill=self)
        else:
            g.set_state(ev.source, ZHONG, True)
            g.say(self, ev.who, f"{g.name(ev.source)}获得【种】")


@register
class Jisheng(Skill):
    """寄生: 锁定技，结束阶段，若无你的【种】，令一名其他角色获得【种】；否则按持有者满足的条件执行：
    ①体力不小于你，其失去1点体力，你回复1点体力；②手牌数不小于你，你获得其一张手牌。乘势：可移除
    【种】。  Both conditions of a holder run in order; where both ran (乘势) the hero may strip its 【种】."""

    id = "jisheng"
    kind = "locked"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who):
            return
        holders = holders_of(g, ev.who)
        if not holders:
            seats = g.seats(others_of=ev.who)
            if not seats:
                return
            (seat,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="give"), self.name,
                           "场上没有你的【种】；令一名其他角色获得【种】。", seats, least=1, most=1, pick="enemy"),
                cancel=False,
            )
            if seat:
                g.set_state(seat[0], ZHONG, True)
                g.say(self, ev.who, f"{g.name(seat[0])}获得【种】")
            return
        for holder in holders:
            if g.finished or not g.alive(holder) or not g.alive(ev.who):
                continue
            did = [False, False]
            if g.hp_of(holder) >= g.hp_of(ev.who):
                g.say(self, ev.who, f"{g.name(holder)}的体力不小于你：其失去1点体力，你回复1点体力")
                yield from g.lose_hp(holder, 1, self.name)
                if g.alive(ev.who) and not g.finished:
                    yield from g.heal(ev.who, 1)
                did[0] = True
            if (g.alive(holder) and g.alive(ev.who) and g.hand(holder) and len(g.hand(holder)) >= len(g.hand(ev.who))):
                g.say(self, ev.who, f"{g.name(holder)}的手牌数不小于你：你获得其一张手牌")
                taken = g.state.random_stream.choice(g.hand(holder))
                yield from g.obtain(ev.who, (taken,))
                did[1] = True
            if all(did) and (yield from g.ask_yes(self, ev.who, f"两个条件都满足；可移除{g.name(holder)}的【种】。")):
                g.set_state(holder, ZHONG, False)
                g.say(self, ev.who, f"移除{g.name(holder)}的【种】")
