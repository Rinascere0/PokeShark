"""咚咚鼠 (pachirisu; the draft v0.8.3 renamed the rat, the id stays)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Jianang(Skill):
    """颊囊: 出牌阶段，当你使用【桃】、【酒】或【无中生有】时，你可以选择延迟其作用，并在此阶段后的一个
    合适时机生效，此效果只可同时存在一次。另外，若于此期间你至少进行了一个回合，你回复一点体力。
    The fitting moment is the start of the hero's next turn: a turn has gone by then, and the hero recovers one
    for it.  The 酒 joined on 2026-12-24 (the user's word: 酒的持续时间只有当回合，效果为当回合伤害+1): the delayed
    drink takes effect at that moment for THAT turn -- the next 杀 deals one more.  The once-a-phase count of the
    drink is spent by the delayed one (the draft v0.8.3: 该牌按已使用计，次数照常)."""

    id = "jianang"

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or ev.how != "use" or not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY
                or ev.kind not in ("tao", "draw_two", "jiu") or g.flag(ev.who, "jianang")):
            return
        if (yield from g.ask_yes(self, ev.who, "可以延迟此牌的作用，于你的下个回合开始时生效，并回复一点体力；此效果只可同时存在一次。")):
            g.set_flag(ev.who, "jianang", ev.kind)
            if ev.kind == "jiu":
                g.spend_jiu(ev.who)              # 次数照常: the phase's own 酒 is the delayed one
            g.set_state(ev.who, "pouch", True)
            g.say(self, ev.who, f"延迟【{g.kind_name(ev.kind)}】的作用")
            ev.void = True

    def on_turn_started(self, g, ev) -> AnyGenerator:
        stored = g.flag(ev.player, "jianang")
        if ev.player != ev.who or not stored:
            return
        g.set_flag(ev.who, "jianang", None)
        g.set_state(ev.who, "pouch", False)
        g.say(self, ev.who, f"经过了一个回合：延迟的【{g.kind_name(stored)}】生效，并回复一点体力")
        yield from g.heal(ev.who, 1)
        if stored == "tao":
            yield from g.heal(ev.who, 1)
        elif stored == "jiu":
            g.set_drunk(ev.who)                  # 当回合伤害+1: the next 杀 of the turn it takes effect in
            g.say(self, ev.who, "本回合下一张【杀】伤害+1")
        else:
            yield from g.draw(ev.who, 2, self.name)
