"""猫鼬斩 (zangoose)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Silie(Skill):
    """撕裂: 当你使用【杀】造成伤害后，你可令目标一张手牌或装备牌获得【切裂】（每名角色限一张）。
    The cut card's own rules stand as the rules write them (unusable, its equipment dead, freed by hurting
    the one who laid it, by a forced move out of its zone or by that one's death -- the engine's cut)."""

    id = "silie"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or ev.kind != "sha" or not g.alive(ev.target)
                or g.flag(ev.target, "cut_card") or not (g.hand(ev.target) or g.equipment(ev.target))):
            return
        cards = tuple(g.hand(ev.target)) + tuple(g.equipment(ev.target))
        picked = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cut"), self.name,
                                        f"可令{g.name(ev.target)}的一张手牌或装备牌获得【切裂】。", cards,
                                        category="cut", pick="least", optional=True, word="不发动", want=True)
        if not picked:
            return
        g.cut(ev.target, picked[0])
        g.say(self, ev.who, f"{g.card_word(picked[0])}获得【切裂】", (picked[0],))
