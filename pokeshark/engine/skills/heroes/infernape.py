"""烈焰猴 (infernape)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, register


def burning(g, ev, skill) -> bool:
    """Whether the 杀 (or, once 猛火 came, the 万箭齐发 too) being resolved is one 点燃 set fire to."""
    if g.flag(ev.who, "dianran_locked"):
        return ev.kind in ("sha", "arrows")
    return ev.kind == "sha" and bool(g.flag(ev.who, "dianran_live"))


@register
class Dianran(Skill):
    """点燃: 出牌阶段限一次，弃置一张红色牌，令本阶段下一张【杀】改为火【杀】。此杀造成伤害后，可弃置
    受伤角色一张装备牌。  After 猛火 it is a locked skill: every 杀 and 万箭齐发 of the hero's is fire, and the
    button is gone."""

    id = "dianran"
    offensive = True
    limit = "play"
    ai_value = 25

    def ready(self, g, player_id: str) -> bool:
        return not g.flag(player_id, "dianran_locked") and bool(g.cards_of(player_id, color="red"))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="cost"), self.name, "弃一张红色牌。",
                                      g.cards_of(player_id, color="red"), category="discard", pick="least")
        yield from g.discard_of(player_id, lost, self)
        g.set_flag(player_id, "dianran", True, until="turn")
        g.set_state(player_id, "burn", True)

    def on_card_committed(self, g, ev) -> None:
        if ev.player != ev.who:
            return
        g.set_flag(ev.who, "dianran_live", None)
        if (ev.how == "use" and is_kill_kind(ev.kind) and g.flag(ev.who, "dianran")
                and not g.flag(ev.who, "dianran_locked")):
            g.set_flag(ev.who, "dianran_live", True, until="turn")
            g.set_flag(ev.who, "dianran", None)
            g.set_state(ev.who, "burn", False)

    def mod_damage_nature(self, g, ev):
        if ev.source == ev.who and burning(g, ev, self):
            return "fire"
        return ev.value

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or ev.nature != "fire" or ev.kind != "sha" or g.flag(ev.who, "dianran_locked")
                or not g.flag(ev.who, "dianran_live") or not g.equipment(ev.target)):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="strip"), self.name,
                                      f"此【杀】对{g.name(ev.target)}造成了伤害；可以弃置其装备区内一张牌。", g.equipment(ev.target),
                                      category="discard", pick="most", optional=True, word="不发动", want=True)
        if not lost:
            return
        yield from g.discard(lost)


@register
class Menghuo(Skill):
    """猛火: 觉醒技，当你处于濒死状态时，你须减一点体力上限并将体力变为等同于全场最少者，然后更新【点燃】
    （锁定技，你使用【杀】或【万箭齐发】造成的伤害均为火焰伤害），并获得【灼炎】。当前回合结束后，你可以
    执行一个额外的回合。"""

    id = "menghuo"
    kind = "awaken"

    def on_dying(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id):
            return
        g.awaken(ev.who, self)
        lowest = min((g.hp_of(seat) for seat in g.seats(others_of=ev.who)), default=1)
        g.say(self, ev.who, f"濒死：减1点体力上限，将体力变为等同于全场最少者（{lowest}），更新【点燃】，获得【灼炎】")
        g.reduce_max_hp(ev.who, 1)
        g.set_hp(ev.who, lowest)
        g.set_flag(ev.who, "dianran_locked", True)
        g.set_state(ev.who, "burn", True)
        g.gain(ev.who, "zhuoyan")
        g.note("【点燃】更新为锁定技：其使用【杀】或【万箭齐发】造成的伤害均为火焰伤害。")
        if g.alive(ev.who) and (yield from g.ask_yes(self, ev.who, "当前回合结束后，可以执行一个额外的回合。")):
            g.extra_turn(ev.who)


@register
class Zhuoyan(Skill):
    """灼炎 (had after 猛火): 每当你将造成一次火焰伤害时，若目标体力比你多，你可令该伤害+1。"""

    id = "zhuoyan"
    offensive = True

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.nature != "fire" or g.hp_of(ev.target) <= g.hp_of(ev.who):
            return
        if (yield from g.ask_yes(self, ev.who, f"将对{g.name(ev.target)}造成火焰伤害；其体力比你多，可以令该伤害+1。")):
            g.say(self, ev.who, "令该伤害+1")                 # the effect is the skill's: the report of 2026-12-27
            ev.amount = int(ev.amount) + 1
