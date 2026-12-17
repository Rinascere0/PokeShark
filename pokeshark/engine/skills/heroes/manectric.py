"""雷电兽 (manectric): 避雷, which turns thunder aside; 静电, the armed blow; 蓄电, the awaken."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


def thunderous(g, ev, skill) -> bool:
    """Whether the damage the hero deals is thunder (静电 armed for the next blow, or locked after 蓄电)."""
    return bool(g.flag(ev.who, "jingdian_locked")) or bool(g.flag(ev.who, "jingdian_next"))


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
    """静电: 出牌阶段开始时，你可以弃置一张牌，令你的下一次伤害变为雷属性。  After 蓄电 everything the
    hero deals is thunder already and nothing is asked.

    (2026-12-17, the user's word: 雷电兽是电狗不是电击魔兽，静电改成「出牌阶段开始时，可以弃一张牌，
    让下一次伤害变为雷电」-- the whole phase of thunder and the owed discard of the old text are gone.)
    The promise sits at ``mod_damage_nature`` while the flag stands and is spent by the first damage the
    hero deals, wherever it lands from."""

    id = "jingdian"
    offensive = True

    def on_play_started(self, g, ev) -> AnyGenerator:
        # the engine fires the play phase's start at the player alone (only=), so ev.who is the hero
        if (g.finished or not g.alive(ev.who) or g.flag(ev.who, "jingdian_locked")
                or not g.areas(ev.who)):
            return
        if not (yield from g.ask_yes(self, ev.who, "可弃置一张牌，令你的下一次伤害变为雷属性。")):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                      "弃置一张牌。", g.areas(ev.who), category="discard", pick="least")
        yield from g.discard_of(ev.who, lost, self)
        g.set_flag(ev.who, "jingdian_next", True)
        g.set_state(ev.who, "lightning", True)
        g.say(self, ev.who, "静电：你的下一次伤害变为雷属性")

    def mod_damage_nature(self, g, ev):
        if ev.source == ev.who and thunderous(g, ev, self):
            return "thunder"
        return ev.value

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source != ev.who:
            return
        if ev.nature == "thunder":
            g.set_flag(ev.who, "jingdian:thunder", int(g.flag(ev.who, "jingdian:thunder", 0)) + int(ev.amount))
        if g.flag(ev.who, "jingdian_next"):
            g.set_flag(ev.who, "jingdian_next", None)
            g.set_state(ev.who, "lightning", bool(g.flag(ev.who, "jingdian_locked")))
            g.say(self, ev.who, "静电：下一次伤害已变为雷属性")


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
