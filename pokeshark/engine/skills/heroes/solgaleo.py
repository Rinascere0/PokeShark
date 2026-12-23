"""索尔迦雷欧 (solgaleo): the locked 金属 and 闪冲 (the pack L00)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

IGNORE_FLAG = "shanchong_ignore"
"""The 杀 whose resolution reads it takes no notice of the named target's armour (the engine reads it beside
青釭剑): the seat it pierces.  Set for the resolution of the one 杀 only (``until="resolution"``)."""

HIT_FLAG = "shanchong_hit"
"""The pierced target this 杀 must lose a card to once the damage lands."""

BONUS_FLAG = "shanchong_bonus"
"""The pierced target this 杀 deals one more damage to."""


@register
class Jinshu(Skill):
    """金属: 锁定技，准备阶段，若你的护甲为0，你获得1点护甲。当你失去护甲时，你摸一张牌。"""

    id = "jinshu"
    kind = "locked"

    def on_preparation(self, g, ev) -> AnyGenerator:
        if g.armour_points(ev.who) == 0:
            g.say(self, ev.who, "护甲为0，获得1点护甲")
            g.gain_armour(ev.who, 1)

    def on_armour_lost(self, g, ev) -> AnyGenerator:
        yield from g.draw(ev.who, 1, self.name)


@register
class Shanchong(Skill):
    """闪冲: 每回合限一次，当你使用【杀】指定目标后，你可令此杀无视其中一名目标的防具，并选择：①此杀对其
    造成伤害后，弃置其一张牌；②消耗1点护甲，令此杀对其伤害+1。"""

    id = "shanchong"
    limit = "turn"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.kind != "sha" or ev.source != ev.who or not g.alive(ev.who) or not g.alive(ev.target):
            return
        if g.times_used(ev.who, self.id, "turn"):
            return
        answer = yield from g.ask_one(
            ev.who, g.prompt_of(self, ev.who, step="pierce"), self.name,
            f"可令此【杀】无视{g.name(ev.target)}的防具，并选择其一。",
            (("pierce_hit", "①无视防具，造成伤害后弃置其一张牌", "first"),
             *((( "pierce_bonus", "②消耗1点护甲，无视防具且伤害+1", "first"),)
               if g.armour_points(ev.who) else ()),
             ("pass", "不发动", "pass")))
        if not isinstance(answer, str) or answer == "pass":
            return
        g.count_use(ev.who, self.id, "turn")
        g.set_flag(ev.who, IGNORE_FLAG, ev.target, until="resolution")
        g.say(self, ev.who, f"此【杀】无视{g.name(ev.target)}的防具")
        if answer == "pierce_hit":
            g.set_flag(ev.who, HIT_FLAG, ev.target, until="resolution")
        elif answer == "pierce_bonus":
            g.set_armour(ev.who, g.armour_points(ev.who) - 1)
            g.say(self, ev.who, "消耗1点护甲，此【杀】伤害+1")
            yield from g.fire("armour_lost", only=ev.who, lost=1)
            g.set_flag(ev.who, BONUS_FLAG, ev.target, until="resolution")

    def mod_damage_amount(self, g, ev):
        if ev.source == ev.who and g.flag(ev.who, BONUS_FLAG) == ev.target and int(ev.value) > 0:
            return int(ev.value) + 1
        return ev.value

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or g.flag(ev.who, HIT_FLAG) != ev.target:
            return
        g.set_flag(ev.who, HIT_FLAG, None)          # one card, once, whoever else the damage visits
        seat = ev.target
        theirs = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if not theirs or not g.alive(seat):
            return
        answer = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="strip"), self.name,
                                      f"弃置{g.name(seat)}的一张牌。",
                                      tuple((f"strip:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard")
                                            for item in theirs))
        if isinstance(answer, str) and answer.startswith("strip:"):
            paid = answer.removeprefix("strip:")
            g.say(self, ev.who, f"弃置{g.name(seat)}的【{g.kind_name(g.card_kind(paid))}】", (paid,))
            yield from g.discard(paid)
