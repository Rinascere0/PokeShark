"""沼王 (quagsire)."""

from __future__ import annotations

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
        mine = g.areas(ev.who)
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="what"), self.name,
                                     "选择一项。", (("discard", "弃置一张牌", "discard"), ("flip", "翻面", "flip")),
                                     pick="discard" if mine else "flip")
        if taken == "discard" and mine:
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="discard"), self.name,
                                          "弃置一张牌。", mine, category="discard", pick="least")
            yield from g.discard_of(ev.who, lost)
        else:
            g.turn_over(ev.who)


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
