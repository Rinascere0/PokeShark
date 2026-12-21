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
        if not g.hand(ev.who) or not g.alive(ev.target) or len(g.pile(ev.target, DOOM)) >= 3:
            return
        first = not g.pile(ev.target, DOOM)
        card_id = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                         f"对{g.name(ev.target)}造成了伤害；可以将一张手牌背面置于其处，称为【厄】（每人至多三张）。", g.hand(ev.who),
                                         category="put", pick="least", optional=True, word="不发动", want=True)
        if not card_id:
            return
        g.say(self, ev.who, f"将一张手牌背面置于{g.name(ev.target)}处，称为【厄】")
        yield from g.to_pile(ev.target, DOOM, card_id, face_down=True, seen_by=ev.who)
        if first:
            g.say(self, ev.who, "其此前没有【厄】，摸一张牌")
            yield from g.draw(ev.who, 1, self.name)

    def on_turn_started(self, g, ev) -> AnyGenerator:
        seat = ev.player                                # the carrier's turn: preparation is only= its owner's skills
        if seat is None or seat == ev.who:
            return
        while g.pile(seat, DOOM) and g.hand(seat) and g.alive(seat):
            # the carrier is asked for the card or for 不翻开: one question a time, asked again while the suits agree
            lost = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="cost"), self.name,
                                          "可以弃置一张手牌并翻开最上方【厄】：花色相同则获得之并可重复，否则盖回并停止。", g.hand(seat),
                                          category="discard", pick="least", optional=True, word="不翻开", want=True)
            if not lost:
                break
            top = g.pile(seat, DOOM)[-1]
            g.state.cards[top].visibility = Visibility.PUBLIC
            yield from g.present("show", seat, card_ids=(top,), label=f"翻开{g.name(seat)}处的【厄】")
            yield from g.discard(lost)
            same = g.card_suit(top) == g.card_suit(lost[0])
            g.say(self, ev.who, f"{g.name(seat)}翻开{g.card_word(top)}，弃置{g.card_word(lost[0])}：花色{'相同' if same else '不同'}", (top,))
            if not same:
                break
            yield from g.obtain(seat, (top,))
        if g.alive(seat) and len(g.pile(seat, DOOM)) >= 3:
            doom = g.pile(seat, DOOM)
            g.say(self, ev.who, f"{g.name(seat)}仍有三张【厄】：失去3点体力", doom)
            yield from g.lose_hp(seat, 3, self.id)
            if g.alive(seat):
                for card_id in g.pile(seat, DOOM):
                    g.state.cards[card_id].visibility = Visibility.PUBLIC
                g.say(self, ev.who, f"{g.name(seat)}存活，获得全部【厄】", g.pile(seat, DOOM))
                yield from g.obtain(seat, g.pile(seat, DOOM))
