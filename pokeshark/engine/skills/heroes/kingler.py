"""劈斩司令 (kingler)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Liren(Skill):
    """利刃: 当你使用杀造成伤害时，你可以选择该角色任一张牌，将之标记为【切裂】状态，每名角色只能存在一张
    被【切裂】的牌。该牌：1.若为手牌，则不可被使用；若在装备区，则失效；2. 不可因任何方式失去，只能通过
    对你造成伤害以取消【切裂】状态。"""

    id = "liren"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.kind != "sha" or not g.alive(ev.target) or g.in_state(ev.target, "cut"):
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}的【杀】造成了伤害；可以选择其一张牌，标记为【切裂】。")):
            return
        card_id = yield from g.name_card_of(ev.who, ev.target, g.prompt_of(self, ev.who, step="card"), self.name,
                                            f"选择{g.name(ev.target)}的一张牌，标记为【切裂】。", areas=("hand", "equipment"))
        if card_id is None or not g.alive(ev.target):
            return
        where = "手牌" if card_id in g.hand(ev.target) else "装备牌"
        g.cut(ev.target, card_id)
        g.say(self, ev.who, f"将{g.name(ev.target)}的一张{where}标记为【切裂】")

    def on_damaged(self, g, ev) -> None:
        if ev.source is not None and g.in_state(ev.source, "cut"):
            g.say(self, ev.who, f"受到了{g.name(ev.source)}造成的伤害，其牌的【切裂】状态取消")
            g.uncut(ev.source)
