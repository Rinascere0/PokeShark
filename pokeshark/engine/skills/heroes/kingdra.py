"""刺龙王 (kingdra)."""

from __future__ import annotations

from pokeshark.engine.skills import DAMAGE_CARDS, AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Juji(Skill):
    """狙击: 出牌阶段，若你的伤害牌的某个目标被抵消效果，则你可令本阶段使用的下一张伤害牌不可被该角色响应。"""

    id = "juji"

    def on_card_dodged(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY
                or ev.kind not in DAMAGE_CARDS or g.flag(ev.who, "juji")):
            return
        if not (yield from g.ask_yes(self, ev.who, f"{g.name(ev.target)}抵消了你的牌；可以令本阶段使用的下一张伤害牌不可被其响应。")):
            return
        g.set_flag(ev.who, "juji", ev.target, until="play")
        g.set_state(ev.who, "snipe", True)
        g.say(self, ev.who, f"本阶段使用的下一张伤害牌不可被{g.name(ev.target)}响应")

    def on_card_committed(self, g, ev) -> None:
        """The next damage card the hero uses is the one: it is marked for as long as it is the card being resolved."""
        if ev.player != ev.who:
            return
        aimed, live = g.flag(ev.who, "juji"), g.flag(ev.who, "juji_live")
        if aimed and not live and ev.how == "use" and ev.kind in DAMAGE_CARDS:
            g.set_flag(ev.who, "juji", None)
            g.set_flag(ev.who, "juji_live", aimed, until="play")
            g.set_state(ev.who, "snipe", False)
            g.say(self, ev.who, f"此牌不可被{g.name(aimed)}响应")
        elif live:
            g.set_flag(ev.who, "juji_live", None)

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
