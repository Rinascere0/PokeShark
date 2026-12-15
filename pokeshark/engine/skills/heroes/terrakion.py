"""代拉基翁 (terrakion): 近战 closes the distance; 英勇 turns its 杀 into near duels."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jinzhan(Skill):
    """近战: 锁定技，你计算与其他角色的距离时-1。"""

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
    """英勇: 出牌阶段，你可将手牌中的【杀】当【决斗】使用，目标须与你距离为1。
    每回合每名角色限一次，合计至多两次。"""

    id = "yingyong"
    ai_value = 70
    ai_feature = "duel"
    offensive = True

    def _left(self, g, player_id: str, seat: str) -> bool:
        return not g.times_used(player_id, f"{self.id}:{seat}", "turn") and g.times_used(player_id, f"{self.id}:all", "turn") < 2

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
        g.count_use(player_id, f"{self.id}:all", "turn")
        yield from g.use_as(player_id, "duel", chosen[0], (target_id,), skill=self)
