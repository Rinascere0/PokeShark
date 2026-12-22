"""沼王 (quagsire)."""

from __future__ import annotations

from pokeshark.engine.segments import Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Chidun(Skill):
    """迟钝: 结束阶段，若你本回合未造成伤害，你可摸两张牌，然后选择一项：①弃置一张牌；②翻面。"""

    id = "chidun"

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who:
            g.count_use(ev.who, "chidun:dealt", "turn")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.times_used(ev.who, "chidun:dealt", "turn") or g.finished or not g.alive(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "本回合未造成伤害；可摸两张牌，然后弃置一张牌或翻面。")):
            return
        yield from g.draw(ev.who, 2, self.name)
        if g.finished or not g.alive(ev.who):
            return
        yield from self._after_draw(g, ev.who)

    def _after_draw(self, g, player_id: str) -> AnyGenerator:
        """What is to be done with the cards drawn: nothing can be got out of it (the draw is done), so the 段
        has no 取消 -- with an empty hand only 翻面 is on it."""
        mine = g.areas(player_id)
        taken, lost = yield from g.ask_segment(
            self, player_id,
            Slot.one(f"{self.id}:what", self.name, "选择一项。",
                     (("discard", "弃置一张牌", "discard"), ("flip", "翻面", "flip")),
                     pick="discard" if mine else "flip"),
            Slot.cards(f"{self.id}:discard", self.name, "弃置一张牌。",
                       lambda before, named: mine if before and before[0][0] == "discard" else None,
                       category="discard", pick="least"),
            cancel=False)
        if taken and taken[0] == "discard" and lost:
            yield from g.discard_of(player_id, lost)
        else:
            g.turn_over(player_id)


@register
class Tianran(Skill):
    """天然: 锁定技，你造成及受到的伤害至多为1（0 不被抬高）。"""

    id = "tianran"
    kind = "locked"

    def mod_damage_fixed(self, g, ev) -> int:
        if ev.target == ev.source or int(ev.value) <= 1:
            return ev.value
        mine = ev.source == ev.who and ev.target != ev.who
        theirs = ev.target == ev.who and ev.source is not None
        if not (mine or theirs):
            return ev.value
        other = ev.target if mine else ev.source
        if not g.applies(self, ev.who, other):
            return ev.value
        if theirs and "jingti" in g.skills_of(ev.source):
            return ev.value          # what 巨金怪 deals cannot be lowered (净体)
        g.say(self, ev.who, "伤害至多为1")
        return 1
