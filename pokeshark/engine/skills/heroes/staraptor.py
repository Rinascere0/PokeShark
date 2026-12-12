"""姆克鹰 (staraptor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Sheshen(Skill):
    """舍身: 锁定技，你使用【杀】造成的伤害+1。每以此法造成一次伤害时，你失去一点体力。"""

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
            return                      # 破格 left the raise out: not dealt "this way", no vigour is lost
        g.say(self, ev.who, "以此法造成了伤害，失去一点体力")
        yield from g.lose_hp(ev.who, 1, self.id)


@register
class Huoming(Skill):
    """豁命: 限定技，当你进入濒死状态时，你可以对任一名角色造成一点伤害，然后立即死亡。"""

    id = "huoming"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "濒死时，可以对任一名角色造成一点伤害，然后立即死亡。")):
            return
        g.awaken(ev.who, self)
        chosen = yield from g.ask_seats(ev.who, f"{self.id}:target", self.name, "对一名角色造成1点伤害，然后立即死亡。",
                                        g.seats(), pick="enemy")
        g.say(self, ev.who, "濒死时发动")
        if chosen:
            yield from g.damage(ev.who, chosen[0], 1, skill=self)
        if g.finished:
            return
        ev.doomed = True
        if g.alive(ev.who):
            yield from g.die(ev.who, None)
