"""恰雷姆 (medicham): the stance of the design draft v0.6.3 -- 攻势 and 守势 instead of the turned card."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

WORD_OF = {"attack": "攻势", "defend": "守势"}
STATE_OF = {"attack": "gongshi", "defend": "shoushi"}


def _stance(g, player_id: str) -> str:
    return g.flag(player_id, "medicham_stance") or "attack"


def _set_stance(g, skill: Skill, player_id: str, side: str) -> None:
    g.set_flag(player_id, "medicham_stance", side)
    g.set_state(player_id, "gongshi", on=side == "attack")
    g.set_state(player_id, "shoushi", on=side == "defend")
    g.say(skill, player_id, f"切换为{WORD_OF[side]}")


@register
class Mingxiang(Skill):
    """冥想: 锁定技，初始为攻势。攻势：你的【杀】伤害+1；守势：每回合首次将受到的伤害-1。每回合首次造成
    或受到伤害后，切换姿态。"""

    id = "mingxiang"
    kind = "locked"

    def on_game_started(self, g, ev) -> None:
        g.set_state(ev.who, "gongshi")           # 初始为攻势: the plate says so from the beginning

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who and self._first_of_turn(g, ev):
            _set_stance(g, self, ev.who, "defend" if _stance(g, ev.who) == "attack" else "attack")

    def on_damaged(self, g, ev) -> None:
        if self._first_of_turn(g, ev):
            _set_stance(g, self, ev.who, "defend" if _stance(g, ev.who) == "attack" else "attack")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source == ev.who and ev.kind == "sha" and _stance(g, ev.who) == "attack" and ev.target != ev.who:
            if g.applies(self, ev.who, ev.target):
                return int(ev.value) + 1
        if ev.target == ev.who and _stance(g, ev.who) == "defend":
            # 每回合首次将受到的伤害-1: the first hit of the turn spends the slot where the -1 is applied, so a
            # hit it brought to zero (which fires no damaged timing) does not spend a second one
            if g.flag(ev.who, "mingxiang_taken") != g.state.turn_number and g.applies(self, ev.who, ev.source):
                g.set_flag(ev.who, "mingxiang_taken", g.state.turn_number, until="turn")
                return max(0, int(ev.value) - 1)
        return ev.value

    def _first_of_turn(self, g, ev) -> bool:
        """Whether this is the first damage of the turn the hero dealt or took -- either kind switches the
        stance once (the draft: 每回合首次造成或受到伤害后)."""
        turn = g.state.turn_number
        if g.flag(ev.who, "mingxiang_first") == turn:
            return False
        g.set_flag(ev.who, "mingxiang_first", turn, until="turn")
        return True


@register
class MingxiangSwitch(Skill):
    """切换姿态: 出牌阶段限一次，你可弃置一张牌切换姿态。"""

    id = "zhuanshi"
    kind = "common"
    limit = "phase"
    label = "切换姿态"

    def ready(self, g, player_id: str) -> bool:
        return bool(g.hand(player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        cards = g.hand(player_id)
        chosen = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="cost"), self.name,
                                        "弃置一张牌，切换姿态。", cards, category="discard", pick="least")
        if not chosen:
            return
        yield from g.discard_of(player_id, (chosen[0],), skill=self)
        if g.finished:
            return
        _set_stance(g, self, player_id, "defend" if _stance(g, player_id) == "attack" else "attack")
