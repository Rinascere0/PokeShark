"""刺龙王 (kingdra)."""

from __future__ import annotations

from pokeshark.engine.skills import DAMAGE_CARDS, AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Juji(Skill):
    """狙击: 出牌阶段，伤害牌对一名角色的效果被其响应抵消后，你可令其获得【狙】。下次以伤害牌指定其为目标时，
    移除其【狙】，其不可响应此牌。阶段结束时清除你施加的【狙】。"""

    id = "juji"

    def on_card_dodged(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY
                or ev.kind not in DAMAGE_CARDS or g.in_state(ev.target, "juji")):
            return
        if not (yield from g.ask_yes(self, ev.who, f"{g.name(ev.target)}抵消了你的牌；可以令其获得【狙】。")):
            return
        g.set_state(ev.target, "juji", True)
        g.set_flag(ev.who, "juji_given", tuple(set(g.flag(ev.who, "juji_given") or ()) | {ev.target}), until="play")
        g.say(self, ev.who, f"{g.name(ev.target)}获得【狙】")

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        """The mark is spent by the card that names its holder: it cannot be answered from there on."""
        if ev.source != ev.who or ev.kind not in DAMAGE_CARDS or not g.in_state(ev.target, "juji"):
            return
        if ev.target not in (g.flag(ev.who, "juji_given") or ()):
            return                                   # not this hero's mark
        g.set_state(ev.target, "juji", False)
        g.set_flag(ev.who, "juji_given", tuple(t for t in g.flag(ev.who, "juji_given") if t != ev.target), until="play")
        g.set_flag(ev.who, "juji_live", ev.target, until="play")
        g.say(self, ev.who, f"此牌不可被{g.name(ev.target)}响应")

    def on_card_committed(self, g, ev) -> None:
        """The unanswerable mark is the one of the card being resolved: a new card clears the last one's."""
        if ev.player != ev.who:
            return
        if g.flag(ev.who, "juji_live"):
            g.set_flag(ev.who, "juji_live", None)

    def on_play_ended(self, g, ev) -> None:
        for seat in g.flag(ev.who, "juji_given") or ():
            g.set_state(seat, "juji", False)
        g.set_flag(ev.who, "juji_given", None)

    def is_unavoidable(self, g, ev) -> bool:
        return ev.source == ev.who and g.flag(ev.who, "juji_live") == ev.target

    def is_kill_unanswerable(self, g, ev) -> bool:
        return ev.source == ev.who and g.flag(ev.who, "juji_live") == ev.target


@register
class Qingkuai(Skill):
    """轻快: 锁定技，出牌阶段，若你装备区没有牌，则你可以使用任意数量的【杀】，且无视距离。"""

    id = "qingkuai"
    kind = "locked"

    def _bare(self, g, player_id: str) -> bool:
        return not g.equipment(player_id)

    def mod_kill_limit(self, g, ev) -> int:
        return 99 if ev.player == ev.who and self._bare(g, ev.who) else ev.value

    def is_kill_ignores_distance(self, g, ev) -> bool:
        return ev.player == ev.who and self._bare(g, ev.who)
