"""袋龙 (kangaskhan)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

QI = "qi"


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
    """蓄气: 回合结束阶段，若你于此回合未使用或打出过任何牌，你可摸一张牌，并将一张牌至于武将牌上方，称为
    【气】。当你的【气】的数量不少于2，你获得【气魄】；否则，你获得【忍气】。"""

    id = "xuqi"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.used_any_card(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "本回合没有使用或打出过牌；可以摸一张牌，并将一张牌置于武将牌上方，称为【气】。")):
            return
        g.say(self, ev.who, "摸一张牌")
        yield from g.draw(ev.who, 1, self.name)
        if g.finished:
            return
        mine = g.areas(ev.who)
        if not mine:
            return
        put = yield from g.ask_cards(ev.who, f"{self.id}:put", self.name, "将一张牌置于武将牌上方，称为【气】。", mine,
                                     category="put", pick="least")
        yield from g.put(self, ev.who, QI, put)
        sync_qi(g, ev.who)


def kills_unavoidable(skill, g, ev) -> bool:
    """Whether the 杀 being used is one 气魄 made unavoidable this turn (it stays so though 气魄 is gone with its 气)."""
    return ev.source == ev.who and ev.kind == "sha" and g.flag(ev.who, "qipo") == g.state.turn_number


@register
class Qipo(Skill):
    """气魄 (had while its hero holds two 气 or more): 出牌阶段，你可弃一张【气】，使你在本回合使用的【杀】
    不可被闪避。"""

    id = "qipo"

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
        g.say(self, player_id, "本回合使用的【杀】不可被闪避")
        sync_qi(g, player_id)

    def is_unavoidable(self, g, ev) -> bool:
        return kills_unavoidable(self, g, ev)


@register
class Renqi(Skill):
    """忍气 (had while its hero holds fewer than two 气): 限定技，当你进入濒死状态时，你可弃置所有【气】并立即
    执行一个额外的回合。若你于该回合内造成了伤害，你可将体力回复至上限，并失去【蓄气】，获得【轻身】。"""

    id = "renqi"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        qi = g.pile(ev.who, QI)
        if not qi or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "濒死时，可以弃置所有【气】并立即执行一个额外的回合。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, f"弃置{len(qi)}张【气】", qi)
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
        dealt = bool(g.flag(ev.who, "renqi_dealt"))
        g.set_flag(ev.who, "renqi_dealt", None)
        if not dealt:
            return
        if (yield from g.ask_yes(self, ev.who, "额外回合内造成了伤害；可以将体力回复至上限，失去【蓄气】，获得【轻身】。",
                                 want=g.hp_of(ev.who) < g.max_hp_of(ev.who))):
            g.say(self, ev.who, "将体力回复至上限，失去【蓄气】，获得【轻身】")
            yield from g.heal(ev.who, 99)
            g.lose(ev.who, "xuqi")
            g.gain(ev.who, "qingshen")
