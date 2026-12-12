"""阿勃梭鲁 (absol)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import Visibility

DOOM = "doom"


@register
class ZaiE(Skill):
    """灾厄: 当你造成伤害时，你可以将一张牌背面朝上置于该武将牌上，称为【厄】。其他角色回合开始时，可选择
    弃置一张手牌并翻开最顶层的【厄】，若两者花色相同，则获得这张【厄】，并可重复此过程直至花色不同。当
    一名角色回合开始时，若其拥有至少三张【厄】，则其立即减3点体力并获得所有【厄】。"""

    id = "zai_e"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if not g.hand(ev.who) or not g.alive(ev.target):
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}造成了伤害；可以将一张牌背面朝上置于其武将牌上，称为【厄】。")):
            return
        card_id = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                         "将一张手牌背面朝上置于其武将牌上。", g.hand(ev.who), category="put", pick="least")
        if card_id:
            g.say(self, ev.who, f"将一张牌背面朝上置于{g.name(ev.target)}的武将牌上，称为【厄】")
            yield from g.to_pile(ev.target, DOOM, card_id, face_down=True, seen_by=ev.who)

    def on_turn_started(self, g, ev) -> AnyGenerator:
        seat = ev.player
        doom = g.pile(seat, DOOM)
        if seat == ev.who or not doom or not g.alive(seat):
            return
        if len(doom) >= 3:
            g.say(self, ev.who, f"{g.name(seat)}拥有至少三张【厄】：减3点体力，获得所有【厄】", doom)
            yield from g.lose_hp(seat, 3, self.id)
            if g.alive(seat):
                for card_id in g.pile(seat, DOOM):
                    g.state.cards[card_id].visibility = Visibility.PUBLIC
                yield from g.obtain(seat, doom)
            return
        while g.pile(seat, DOOM) and g.hand(seat) and g.alive(seat):
            if not (yield from g.ask_yes(self, seat, f"可以弃置一张手牌并翻开最顶层的【厄】：花色相同则获得之，并可重复。", as_other=True)):
                break
            lost = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="cost"), self.name, "弃置一张手牌。", g.hand(seat),
                                          category="discard", pick="least")
            top = g.pile(seat, DOOM)[-1]
            g.state.cards[top].visibility = Visibility.PUBLIC
            yield from g.present("show", seat, card_ids=(top,), label=f"翻开{g.name(seat)}武将牌上的【厄】")
            yield from g.discard(lost)
            same = g.card_suit(top) == g.card_suit(lost[0])
            g.say(self, ev.who, f"{g.name(seat)}翻开{g.card_word(top)}，弃置{g.card_word(lost[0])}：花色{'相同' if same else '不同'}", (top,))
            if not same:
                break
            yield from g.obtain(seat, (top,))
