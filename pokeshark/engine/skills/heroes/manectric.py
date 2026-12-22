"""雷电兽 (manectric): 避雷, which turns thunder aside; 静电, the armed blow; 蓄电, the awaken."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


def thunderous(g, ev, skill) -> bool:
    """Whether the damage the hero deals is thunder (静电 armed for the next blow, or locked after 蓄电)."""
    return bool(g.flag(ev.who, "jingdian_locked")) or bool(g.flag(ev.who, "jingdian_next"))


@register
class Bilei(Skill):
    """避雷: 每阶段限一次，当一次雷属性伤害即将生效，你可以选择：1.取消之并回复一点体力 2.转移之。"""

    id = "bilei"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        """The choice and (on the way of the transfer) whom, as the text says (2026-12-22, the user's rule: 遵从
        技能的顺序逻辑): for the person both in one 段 -- the choice (a button on the line), the seat, 确定 -- and
        取消 before that and the damage lands as it was.  A computer seat is asked the choice (its way to choose
        nothing among its options) and then whom, as it always was: the seat's place is not on the way of the
        cancel.  Not asked of the damage the hero itself deals (静电, 蓄电): one does not turn aside one's own
        strike, and cancelling it would but heal the hero."""
        if (ev.nature != "thunder" or g.times_used(ev.who, self.id, "phase") or not g.alive(ev.who)
                or ev.source == ev.who):
            return
        targets = g.seats(others_of=ev.target)
        try:
            taken, seat = yield from g.ask_segment(
                self, ev.who,
                Slot.one(f"{self.id}:choose", self.name,
                         f"一次雷属性伤害即将生效（对{g.name(ev.target)}）；可以取消之并回复一点体力，或转移之。",
                         (("cancel", "取消之并回复一点体力", "cancel"), ("move", "转移之", "move")), pick="cancel",
                         out=("pass", "不发动", "pass"), asked={"optional": True, "want": True}),
                Slot.seats(f"{self.id}:target", self.name, "将这次伤害转移给一名其他角色。",
                           lambda before, named: targets if before and before[0] and before[0][0] == "move" else None,
                           pick="enemy"),
            )
        except Declined:
            return                                              # the person's 取消: the damage lands as it was
        if not taken:
            return                                              # the computer's 不发动: the damage lands as it was
        g.count_use(ev.who, self.id, "phase")
        if taken[0] == "cancel":
            g.say(self, ev.who, "取消这次伤害，回复一点体力")
            ev.prevented = True
            yield from g.heal(ev.who, 1)
            return
        if seat:
            g.say(self, ev.who, f"将这次伤害转移给{g.name(seat[0])}")
            ev.target = seat[0]


@register
class Jingdian(Skill):
    """静电: 出牌阶段，你可以弃置一张牌，令你于本阶段的下一次伤害变为雷属性。  After 蓄电 everything the
    hero deals is thunder already and the button is gone.

    (2026-12-17, the user's words, twice: first 出牌阶段开始时…下一次伤害, then -- this text -- 出牌阶段时
    你可以弃一张牌，让本阶段下一次伤害变为雷电伤害.  A button of the play phase; the promise it buys lasts
    to the end of THIS play phase (``until="play"``) or to the blow it made thunder, whichever first.)"""

    id = "jingdian"
    offensive = True
    ai_value = 15

    def ready(self, g, player_id: str) -> bool:
        return (not g.flag(player_id, "jingdian_locked") and not g.flag(player_id, "jingdian_next")
                and bool(g.areas(player_id)))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="cost"), self.name,
                                      "弃置一张牌，你于本阶段的下一次伤害变为雷属性。", g.areas(player_id),
                                      category="discard", pick="least")
        yield from g.discard_of(player_id, lost, self)
        g.set_flag(player_id, "jingdian_next", True, until="play")
        g.set_state(player_id, "lightning", True)
        g.say(self, player_id, "静电：你于本阶段的下一次伤害变为雷属性")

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
            # the armed blow landed: what is spent is spent (the flag expires with the phase either way)
            g.set_flag(ev.who, "jingdian_next", None)
            g.set_state(ev.who, "lightning", bool(g.flag(ev.who, "jingdian_locked")))
            g.say(self, ev.who, "静电：本阶段的下一次伤害已变为雷属性")

    def on_play_ended(self, g, ev) -> None:
        # the promise went with the phase (the flag expires by its until); the display goes with it, unless
        # 蓄电 has locked the skill: everything stays thunder then
        g.set_state(ev.who, "lightning", bool(g.flag(ev.who, "jingdian_locked")))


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
