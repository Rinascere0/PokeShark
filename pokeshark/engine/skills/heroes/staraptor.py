"""姆克鹰 (staraptor)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Sheshen(Skill):
    """舍身: 锁定技，你的【杀】伤害+1。此杀结算后，若造成过伤害，你失去1点体力并摸两张牌。"""

    id = "sheshen"
    kind = "locked"

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha":
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) + 1

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha" or g.ignored(self, ev.who, ev.target):
            return                      # 破格 left the raise out: not dealt "this way", nothing is paid
        g.say(self, ev.who, "以此法造成了伤害，失去1点体力并摸两张牌")
        yield from g.lose_hp(ev.who, 1, self.id)
        if g.alive(ev.who):
            yield from g.draw(ev.who, 2, self.name)


@register
class Huoming(Skill):
    """豁命: 限定技，进入濒死时，你可对一名其他角色造成2点伤害；若其因此死亡，你回复至1点体力，
    否则你立即死亡。"""

    id = "huoming"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id):
            return
        others = tuple(seat for seat in g.seats(others_of=ev.who) if g.alive(seat))
        if not others:
            return                      # nobody to strike: there is nothing to ask
        try:
            (chosen,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(f"{self.id}:target", self.name,
                           "濒死时，可以对一名其他角色造成2点伤害；若其因此死亡，你回复至1点体力，否则你立即死亡。",
                           others, least=1, most=1, pick="enemy", asked={"optional": True, "want": True}),
            )
        except Declined:
            return                      # 不发动: the dying goes on as it would, and the skill is not spent
        if not chosen:
            return                      # 不发动: the dying goes on as it would, and the skill is not spent
        g.awaken(ev.who, self)
        g.say(self, ev.who, "濒死时发动")
        yield from g.damage(ev.who, chosen[0], 2, skill=self)
        if g.finished:
            return
        if not g.alive(chosen[0]):
            g.say(self, ev.who, "其因此死亡，回复至1点体力")
            g.set_hp(ev.who, 1)         # back from the brink: the blow found its mark
            return
        ev.doomed = True
        if g.alive(ev.who):
            yield from g.die(ev.who, None)
