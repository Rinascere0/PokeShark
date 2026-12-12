"""路卡利欧 (lucario)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Bodao(Skill):
    """波导: 当你将造成一次伤害时，你可以防止之；当你将受到一次伤害时，伤害来源可防止之。"""

    id = "bodao"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.source == ev.who and ev.target != ev.who:
            if (yield from g.ask_yes(self, ev.who, f"将对{g.name(ev.target)}造成{ev.amount}点伤害；可以防止之。", want=False)):
                g.say(self, ev.who, f"防止了对{g.name(ev.target)}的伤害")
                ev.prevented = True
        elif ev.target == ev.who and ev.source not in (None, ev.who):
            if (yield from g.ask_yes(self, ev.source, f"{g.name(ev.who)}将受到{ev.amount}点伤害；你可以防止之。", want=False,
                                     as_other=True)):
                g.say(self, ev.who, f"{g.name(ev.source)}防止了这次伤害")
                ev.prevented = True
