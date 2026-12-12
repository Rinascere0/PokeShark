"""雷电兽 (electivire)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


def thunderous(g, ev, skill) -> bool:
    """Whether the damage the hero deals is thunder (静电 started in this play phase, or locked after 蓄电)."""
    return bool(g.flag(ev.who, "jingdian_locked")) or bool(g.flag(ev.who, "jingdian"))


@register
class Bilei(Skill):
    """避雷: 每阶段限一次，当一次雷属性伤害即将生效，你可以选择：1.取消之并回复一点体力 2.转移之。"""

    id = "bilei"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        # not asked of the damage the hero itself deals (静电, 蓄电): one does not turn aside one's own strike, and
        # cancelling it would but heal the hero
        if (ev.nature != "thunder" or g.times_used(ev.who, self.id, "phase") or not g.alive(ev.who)
                or ev.source == ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, f"一次雷属性伤害即将生效（对{g.name(ev.target)}）；可以取消之并回复一点体力，或转移之。")):
            return
        g.count_use(ev.who, self.id, "phase")
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="choose"), self.name, "选择一项。",
                                     (("cancel", "取消之并回复一点体力", "cancel"), ("move", "转移之", "move")), pick="cancel")
        if taken == "cancel":
            g.say(self, ev.who, "取消这次伤害，回复一点体力")
            ev.prevented = True
            yield from g.heal(ev.who, 1)
            return
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name, "将这次伤害转移给一名其他角色。",
                                      g.seats(others_of=ev.target), pick="enemy")
        if seat:
            g.say(self, ev.who, f"将这次伤害转移给{g.name(seat[0])}")
            ev.target = seat[0]


@register
class Jingdian(Skill):
    """静电: 出牌阶段，你可以弃一张牌并使此阶段造成的伤害均为雷属性。若你于此阶段没有造成任何伤害，你须在
    下一个弃牌阶段额外弃一张牌。  After 蓄电 it is a locked skill: everything the hero deals is thunder, and the
    button is gone."""

    id = "jingdian"
    offensive = True
    ai_value = 15

    def ready(self, g, player_id: str) -> bool:
        return not g.flag(player_id, "jingdian_locked") and bool(g.areas(player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="cost"), self.name, "弃一张牌，此阶段造成的伤害均为雷属性。",
                                      g.areas(player_id), category="discard", pick="least")
        yield from g.discard_of(player_id, lost, self)
        g.set_flag(player_id, "jingdian", True, until="play")
        g.set_state(player_id, "lightning", True)

    def mod_damage_nature(self, g, ev):
        if ev.source == ev.who and thunderous(g, ev, self):
            return "thunder"
        return ev.value

    def on_play_ended(self, g, ev) -> None:
        if g.flag(ev.who, "jingdian") and not g.times_used(ev.who, "jingdian:dealt", "play"):
            g.set_flag(ev.who, "jingdian_owe", True)
        g.set_state(ev.who, "lightning", bool(g.flag(ev.who, "jingdian_locked")))      # kept after 蓄电: locked

    def on_discard_phase(self, g, ev) -> None:
        if g.flag(ev.who, "jingdian_owe"):
            g.set_flag(ev.who, "jingdian_owe", None)
            ev.excess = int(ev.excess) + 1

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source != ev.who:
            return
        g.count_use(ev.who, "jingdian:dealt", "play")
        if ev.nature == "thunder":
            g.set_flag(ev.who, "jingdian:thunder", int(g.flag(ev.who, "jingdian:thunder", 0)) + int(ev.amount))


@register
class Xudian(Skill):
    """蓄电: 觉醒技，当你造成至少3点雷属性伤害时，你须减一点体力上限并更新【静电】（锁定技，你造成的伤害
    均为雷属性）。"""

    id = "xudian"
    kind = "awaken"

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source != ev.who or g.spent(ev.who, self.id) or int(g.flag(ev.who, "jingdian:thunder", 0)) < 3:
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "造成了至少3点雷属性伤害：减1点体力上限，更新【静电】")
        g.reduce_max_hp(ev.who, 1)
        g.set_flag(ev.who, "jingdian_locked", True)
        g.set_state(ev.who, "lightning", True)
        g.note("【静电】更新为锁定技：其造成的伤害均为雷属性。")
