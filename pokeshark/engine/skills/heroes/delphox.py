"""妖火红狐 (delphox): 魔术, which plunders the gear of what its damage hurt."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Moshu(Skill):
    """魔术: 当你造成伤害时，你可以获得目标装备区一张牌。若其装备区没有牌，改为弃置其一张手牌。

    The hand being hidden, the discarded card is drawn at random (爆裂's convention); a card of the
    equipment area is chosen by the hero.  The trigger hears of no damage the hero dealt itself."""

    id = "moshu"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.target == ev.who or not g.alive(ev.who) or not g.alive(ev.target) or g.finished:
            return
        gear = tuple(g.equipment(ev.target))
        if gear:
            if not (yield from g.ask_yes(self, ev.who, f"可获得{g.name(ev.target)}装备区的一张牌。")):
                return
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                          f"获得{g.name(ev.target)}装备区的一张牌。", gear, category="take", pick="most")
            g.say(self, ev.who, f"魔术：获得{g.name(ev.target)}装备区的牌")
            yield from g.obtain(ev.who, lost)
            return
        hand = tuple(g.hand(ev.target))
        if not hand:
            return
        if not (yield from g.ask_yes(self, ev.who, f"可弃置{g.name(ev.target)}的一张手牌。")):
            return
        lost = (g.state.random_stream.choice(list(hand)),)
        g.say(self, ev.who, f"魔术：弃置{g.name(ev.target)}的一张手牌")
        yield from g.discard_of(ev.who, lost, self)
