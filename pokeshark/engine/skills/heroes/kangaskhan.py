"""袋龙 (kangaskhan)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

QI = "qi"
MOST_QI = 3


def sync_qi(g, player_id: str) -> None:
    """With two 气 or more the hero has 气魄, with fewer 忍气 (one of the two, never both)."""
    if len(g.pile(player_id, QI)) >= 2:
        g.gain(player_id, "qipo")
        g.lose(player_id, "renqi")
    else:
        g.gain(player_id, "renqi")
        g.lose(player_id, "qipo")


@register
class Xuqi(Skill):
    """蓄气: 结束阶段，若本回合未造成伤害，你可摸一张牌，再将一张手牌置为【气】（至多三张）。
    至少两张时拥有【气魄】，仅一张时拥有【忍气】。"""

    id = "xuqi"

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who:
            g.set_flag(ev.who, "xuqi_dealt", True, until="turn")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.flag(ev.who, "xuqi_dealt") or len(g.pile(ev.who, QI)) >= MOST_QI:
            return
        if not (yield from g.ask_yes(self, ev.who, "本回合没有造成过伤害；可以摸一张牌，并将一张手牌置为【气】。")):
            return
        g.say(self, ev.who, "摸一张牌")
        yield from g.draw(ev.who, 1, self.name)
        if g.finished:
            return
        mine = g.areas(ev.who)
        if not mine:
            return
        put = yield from g.ask_cards(ev.who, f"{self.id}:put", self.name, "将一张手牌置于武将牌上方，称为【气】。", mine,
                                     category="put", pick="least")
        yield from g.put(self, ev.who, QI, put)
        sync_qi(g, ev.who)


def kills_unavoidable(skill, g, ev) -> bool:
    """Whether the 杀 being used is one 气魄 made unavoidable this turn (it stays so though 气魄 is gone with its 气)."""
    return ev.source == ev.who and ev.kind == "sha" and g.flag(ev.who, "qipo") == g.state.turn_number


@register
class Qipo(Skill):
    """气魄 (had while its hero holds two 气 or more): 出牌阶段限一次，弃置一张【气】，本回合你的【杀】
    不可被【闪】响应。"""

    id = "qipo"
    limit = "phase"

    def ready(self, g, player_id: str) -> bool:
        return bool(g.pile(player_id, QI))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        qi = g.pile(player_id, QI)
        chosen = yield from g.ask_cards(player_id, f"{self.id}:cost", self.name, "弃置一张【气】。", qi,
                                        category="discard", pick="least")
        if not chosen:
            return
        yield from g.discard_of(player_id, chosen, self)
        g.set_flag(player_id, "qipo", g.state.turn_number, until="turn")
        g.say(self, player_id, "本回合使用的【杀】不可被【闪】响应")
        sync_qi(g, player_id)

    def is_unavoidable(self, g, ev) -> bool:
        return kills_unavoidable(self, g, ev)


@register
class Renqi(Skill):
    """忍气 (had while its hero holds fewer than two 气): 限定技，进入濒死时，你可弃置全部【气】，回复至
    1点体力。当前回合结束后执行一个额外回合：若造成过伤害，回复至体力上限，失去【蓄气】并获得【轻身】；
    否则失去1点体力。"""

    id = "renqi"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        qi = g.pile(ev.who, QI)
        if not qi or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "濒死时，可以弃置全部【气】，回复至1点体力；当前回合结束后执行一个额外回合。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, f"弃置{len(qi)}张【气】，回复至1点体力", qi)
        yield from g.discard(qi)
        g.set_hp(ev.who, 1)              # back from the brink: a dead hero would take no extra turn
        g.set_flag(ev.who, "renqi", "waiting")
        g.extra_turn(ev.who)

    def is_unavoidable(self, g, ev) -> bool:
        return kills_unavoidable(self, g, ev)

    def on_turn_started(self, g, ev) -> None:
        if ev.player == ev.who and g.flag(ev.who, "renqi") == "waiting":
            g.set_flag(ev.who, "renqi", g.state.turn_number)

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who and g.flag(ev.who, "renqi") == g.state.turn_number:
            g.set_flag(ev.who, "renqi_dealt", True)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.flag(ev.who, "renqi") != g.state.turn_number:
            return
        g.set_flag(ev.who, "renqi", None)
        if g.flag(ev.who, "renqi_dealt"):
            g.set_flag(ev.who, "renqi_dealt", None)
            g.say(self, ev.who, "额外回合内造成了伤害，回复至体力上限，失去【蓄气】，获得【轻身】")
            yield from g.heal(ev.who, 99)
            g.lose(ev.who, "xuqi")
            g.gain(ev.who, "qingshen")
            return
        g.set_flag(ev.who, "renqi_dealt", None)
        g.say(self, ev.who, "额外回合内没有造成伤害，失去1点体力")
        yield from g.lose_hp(ev.who, 1, self.id)
