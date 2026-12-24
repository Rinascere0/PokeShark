"""代拉基翁 (terrakion): 近战 closes the distance; 英勇 turns its 杀 into near duels."""

from __future__ import annotations

from pokeshark.data.cards import SHA_KINDS, is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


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
    opens = True                             # the button opens it; its 段 asks for the card, then the seats
    ai_value = 70
    ai_feature = "duel"
    offensive = True

    def _left(self, g, player_id: str, seat: str) -> bool:
        return not g.times_used(player_id, f"{self.id}:{seat}", "turn") and g.times_used(player_id, f"{self.id}:all", "turn") < 2

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not g.cards_of(player_id, kinds=SHA_KINDS, equipment=False):
            return ()
        return tuple(seat for seat in g.seats(others_of=player_id)
                     if g.distance(player_id, seat) <= 1 and self._left(g, player_id, seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The card first and the seat after it, as the text says (2026-12-21, the user's rule: 遵从技能的顺序逻辑,
        and their word on this very skill: 点技能触发选牌，选完牌选合法座位，然后点确定即发动): for the person both in
        one 段 -- 点「英勇」, a 杀, a seat, 确定 -- and 取消 before that and nothing was used.  A computer names the seat with the button, as it always did, and
        is asked for the card."""
        kills = g.cards_of(player_id, kinds=SHA_KINDS, equipment=False)
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name,
                       lambda before, named: f"将一张【杀】当【决斗】对{g.name(named[0])}使用。" if named
                       else "将一张【杀】当【决斗】使用。",
                       kills, category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此【决斗】的目标。", lambda before, named: self.targets(g, player_id),
                       holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats:
            return
        g.count_use(player_id, f"{self.id}:{seats[0]}", "turn")
        g.count_use(player_id, f"{self.id}:all", "turn")
        yield from g.use_as(player_id, "duel", card[0], (seats[0],), skill=self)
