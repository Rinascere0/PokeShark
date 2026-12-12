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
    """远视: 锁定技，当你有手牌时，你跳过摸牌阶段；当你失去最后一张手牌时，你立即摸两张牌。"""

    id = "yuanshi"
    kind = "locked"

    def is_skip_draw(self, g, ev) -> bool:
        return ev.player == ev.who and bool(g.hand(ev.who))

    def on_card_left(self, g, ev) -> AnyGenerator:
        if ev.how == "shown" or g.hand(ev.who):
            return
        g.say(self, ev.who, "失去最后一张手牌，摸两张牌")
        yield from g.draw(ev.who, 2, self.name)


@register
class Wangpai(Skill):
    """王牌: 当你因响应而需要打出一张牌时，若你只有一张手牌且与之类型相同，你可以将该牌打出代替之。"""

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
