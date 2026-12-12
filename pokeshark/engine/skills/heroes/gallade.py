"""艾路雷朵 (gallade)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jinzhan(Skill):
    """近战: 锁定技，你计算与其他角色距离时-1。"""

    id = "jinzhan"
    kind = "locked"

    def mod_distance(self, g, ev) -> int:
        if ev.source != ev.who:
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) - 1


@register
class Yingyong(Skill):
    """英勇: 你对距离不大于1的角色可以将【杀】当作【决斗】使用，每回合每名角色限一次。"""

    id = "yingyong"
    ai_value = 70
    ai_feature = "duel"
    offensive = True

    def _left(self, g, player_id: str, seat: str) -> bool:
        return not g.times_used(player_id, f"{self.id}:{seat}", "turn")

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not g.cards_of(player_id, kinds=("sha",), equipment=False):
            return ()
        return tuple(seat for seat in g.seats(others_of=player_id)
                     if g.distance(player_id, seat) <= 1 and self._left(g, player_id, seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        kills = g.cards_of(player_id, kinds=("sha",), equipment=False)
        chosen = yield from g.ask_cards(player_id, f"{self.id}:card", self.name,
                                        f"将一张【杀】当【决斗】对{g.name(target_id)}使用。", kills, category="use", pick="least")
        if not chosen:
            return
        g.count_use(player_id, f"{self.id}:{target_id}", "turn")
        yield from g.use_as(player_id, "duel", chosen[0], (target_id,), skill=self)
