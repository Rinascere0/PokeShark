"""巨金怪 (metagross)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jingti(Skill):
    """净体: 锁定技，你造成的伤害不可被降低。你受到的伤害均视为普通伤害。"""

    id = "jingti"
    kind = "locked"

    def mod_damage_floor(self, g, ev) -> int:
        """What the damage it deals may not be lowered below: what it was before any skill had a say."""
        if ev.source != ev.who or ev.target == ev.who:
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return max(ev.value, int(ev.start))

    def mod_damage_nature(self, g, ev):
        if ev.target != ev.who or ev.value == "normal":
            return ev.value
        if not g.applies(self, ev.who, ev.source):
            return ev.value
        return "normal"


@register
class Yingzhao(Skill):
    """硬爪: 你对距离为1的目标使用的【杀】命中后，你可以弃一张基本牌并令此【杀】伤害+1。"""

    id = "yingzhao"

    def on_card_hit(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha" or g.distance(ev.who, ev.target) != 1:
            return
        basic = g.basic_cards(ev.who)
        if not basic:
            return
        lost = yield from g.ask_cards(ev.who, f"{self.id}:cost", self.name,
                                      f"对{g.name(ev.target)}的【杀】命中了；可以弃一张基本牌，令此【杀】伤害+1。", basic,
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if not lost:
            return
        yield from g.discard_of(ev.who, lost, self)
        ev.bonus = int(ev.bonus) + 1
