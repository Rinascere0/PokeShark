"""太阳精灵 (espeon)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.data.cards import CardCategory
from pokeshark.engine.skills import AnyGenerator, Skill, register

CATEGORY_OF = {"shan": CardCategory.BASIC, "sha": CardCategory.BASIC, "tao": CardCategory.BASIC,
               "negate": CardCategory.TRICK}
"""What sort of card each one a player may have to answer with is."""


@register
class Yuanshi(Skill):
    """远视: 锁定技，摸牌阶段开始时若有手牌，跳过该阶段；每回合限两次，失去最后一张手牌后摸两张牌。"""

    id = "yuanshi"
    kind = "locked"

    def is_skip_draw(self, g, ev) -> bool:
        return ev.player == ev.who and bool(g.hand(ev.who))

    def on_card_left(self, g, ev) -> AnyGenerator:
        if ev.how == "shown" or g.hand(ev.who) or g.times_used(ev.who, self.id, "turn") >= 2:
            return
        g.count_use(ev.who, self.id, "turn")
        g.say(self, ev.who, "失去最后一张手牌，摸两张牌")
        yield from g.draw(ev.who, 2, self.name)


@register
class Wangpai(Skill):
    """王牌: 需要响应时，若仅有一张手牌且与所需牌类别相同，可将其当所需牌使用或打出。"""

    id = "wangpai"

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        hand = g.hand(player_id)
        if len(hand) != 1:
            return ()
        card_id = hand[0]
        same = CARD_KIND_BY_ID[g.card_kind(card_id)].category is CATEGORY_OF[kind]
        if g.card_kind(card_id) == kind or not same:
            return ()
        return ((card_id, f"当【{g.kind_name(kind)}】打出"),)
