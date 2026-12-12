"""长尾怪手 (aipom)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

NOT_A_LOSS = ("used", "played", "shown")
"""How a card left that is not losing it: used, played in answer, or shown and taken back."""

LEFT_AS = {"discarded": "弃置", "obtained": "被其他角色获得", "taken": "被其他角色获得", "moved": "移动"}
"""How a card left that 珍藏 hears of, and the word of it."""


@register
class Zhencang(Skill):
    """珍藏: 每当一张牌因获得、弃置或移动而离开你的区域时，你可以立刻获得之，然后弃置一张牌。"""

    id = "zhencang"

    def on_card_left(self, g, ev) -> AnyGenerator:
        for card_id in ev.cards:
            if ev.how in NOT_A_LOSS or g.holder_of(card_id) == ev.who:
                continue            # used or played, shown and taken back, or back in the hero's own areas
            taken = yield from g.ask_yes(self, ev.who, f"一张牌因{LEFT_AS.get(ev.how, '移动')}离开了你的区域；可以获得之，然后弃置一张牌。",
                                         want=len(g.hand(ev.who)) < g.hp_of(ev.who))
            if not taken:
                continue
            g.say(self, ev.who, f"获得{g.card_word(card_id)}", (card_id,), private=ev.how != "discarded")
            yield from g.obtain(ev.who, (card_id,))
            if g.finished:
                return
            mine = g.areas(ev.who)
            if mine:
                lost = yield from g.ask_cards(ev.who, f"{self.id}:discard", self.name, "弃置一张牌。", mine,
                                              category="discard", pick="least")
                yield from g.discard_of(ev.who, lost, self)
