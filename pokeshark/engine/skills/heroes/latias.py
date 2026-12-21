"""拉帝亚斯 (latias)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

FOG = "fog"

CAP_PER_HOLDER = 3
"""A character holds at most three 雾 (the draft's 每人至多三张)."""

CAP_PER_TURN = 2
"""迷雾 acts at most twice a turn (the draft's 每回合限两次)."""


def fog_of(g, player_id: str) -> int:
    return len(g.pile(player_id, FOG))


@register
class Miwu(Skill):
    """迷雾: 每回合限两次，对其他角色造成伤害后，你可摸一张牌，再将一张手牌置于其处，称为【雾】（每人至多
    三张）。有【雾】的角色计算与你的距离+1；有三张时，其每回合首次对你造成的伤害-1。"""

    id = "miwu"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (not g.hand(ev.who) or not g.alive(ev.target) or fog_of(g, ev.target) >= CAP_PER_HOLDER
                or g.times_used(ev.who, self.id, "turn") >= CAP_PER_TURN):
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}造成了伤害；可摸一张牌，再将一张手牌置于其武将牌上方，称为【雾】。")):
            return
        g.count_use(ev.who, self.id, "turn")
        yield from g.draw(ev.who, 1, self.name)
        if g.finished or not g.alive(ev.who) or not g.alive(ev.target) or not g.hand(ev.who):
            return
        put = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="put"), self.name,
                                     f"将一张手牌置于{g.name(ev.target)}的武将牌上方，称为【雾】。", g.hand(ev.who),
                                     category="put", pick="least")
        yield from g.put(self, ev.who, FOG, put, over=ev.target)
        count = fog_of(g, ev.target)
        if count >= 3:
            g.say(self, ev.who, f"{g.name(ev.target)}持有{count}张【雾】：与你的距离+1，每回合对你造成的第一次伤害-1")
        else:
            g.say(self, ev.who, f"{g.name(ev.target)}持有{count}张【雾】：与你的距离+1")

    def mod_distance(self, g, ev) -> int:
        if ev.target == ev.who and fog_of(g, ev.source) >= 1:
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
    """净化: 限定技，出牌阶段，令任意名有【雾】的角色分别执行你选择的一项：①弃置全部【雾】，若至少三张则
    翻面，否则弃置等量的牌；②获得其全部【雾】。"""

    id = "jinghua"
    kind = "limited"

    WHAT = (("clear", "弃置其全部【雾】（至少三张则翻面，否则其弃置等量的牌）", "clear"),
            ("take", "令其获得其全部【雾】", "take"))
    """What is done to the holder chosen (the skill's own second place)."""

    def ready(self, g, player_id: str) -> bool:
        return bool(g.with_pile(FOG))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """Whom, then what is done to them, a pair at a time as the text says (2026-12-21, the user's rule: 遵从
        技能的顺序逻辑): each pair is one 段 -- 点「净化」, a holder, what is done to them, 确定 -- done, then the
        next pair, until 取消 or nobody is left.  取消 at the first 段 and the skill was not used; at a later one
        the pairs before stand.  A computer is asked whom by the question that carried 不再选择 first -- its way
        of ending the choosing (``Slot.one``'s ``out``) -- and what, where it chose somebody."""
        holders = [seat for seat, cards in g.with_pile(FOG)]
        while holders and not g.finished:
            who, what = yield from g.ask_segment(
                self, player_id,
                Slot.one(f"{self.id}:who", self.name, "对任意名角色选择一项；不再选择则结束。",
                         tuple((seat, f"{g.name(seat)}（{fog_of(g, seat)}张【雾】）", "target") for seat in holders),
                         pick="first", out=("stop", "不再选择", "stop")),
                Slot.one(f"{self.id}:what", self.name,
                         lambda before, seats: f"对{g.name(before[0][0])}选择一项。" if before and before[0]
                         and before[0][0] != "stop" else "选择一项。",
                         lambda before, seats: () if before and before[0] and before[0][0] == "stop" else self.WHAT,
                         pick="first"))
            if not who or who[0] == "stop":
                break
            seat = who[0]
            holders.remove(seat)
            fog = g.pile(seat, FOG)
            if what and what[0] == "clear":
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
            elif fog:
                g.say(self, player_id, f"令{g.name(seat)}获得其{len(fog)}张【雾】", fog)
                yield from g.obtain(seat, fog)
