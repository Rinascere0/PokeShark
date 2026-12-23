"""太阳精灵 (espeon)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.data.cards import CardCategory, is_kill_kind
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
    """王牌: 需要使用基本牌或需要响应牌时，若仅有一张手牌且与所需牌类别相同，可将其当所需牌使用或打出。"""

    id = "wangpai"

    def uses_as(self, g, player_id: str, card_id: str) -> tuple[str, ...]:
        # 出牌阶段需要使用基本牌: the sole card of the hand as the basic card it is not (2026-12-22, the user's word:
        # 需要使用基本牌或需要响应牌时都可以——出牌阶段用杀桃无懈，回合外用杀闪桃酒无懈).  The game has no 【酒】 (the
        # way 舞步 says so already), and 无懈可击 is used at its windows alone: the play phase offers the basic kinds
        hand = g.hand(player_id)
        if len(hand) != 1 or hand[0] != card_id:
            return ()
        kind = g.card_kind(card_id)
        if CARD_KIND_BY_ID[kind].category is not CardCategory.BASIC:
            return ()
        # the kinds of the 军争 deck included (2026-12-23, the user's word: 应该出选项 火杀 雷杀 杀 酒 桃,
        # 其中合法的才显示——the legality is the action builder's: a 杀 only where one may be used and whom,
        # the 桃 while wounded, the 酒 once a turn).  The order is the user's list
        return tuple(as_kind for as_kind in ("sha_fire", "sha_thunder", "sha", "jiu", "tao") if as_kind != kind)

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        hand = g.hand(player_id)
        if len(hand) != 1:
            return ()
        card_id = hand[0]
        kind_of_card = g.card_kind(card_id)
        same = CARD_KIND_BY_ID[kind_of_card].category is CATEGORY_OF[kind]
        # the card is what is asked for already -- a 火杀 and a 雷杀 too where a 杀 is asked (the 军争篇's two
        # kinds, 2026-12-23): the engine offers them by themselves, and the skill lent them a second time
        if kind_of_card == kind or (kind == "sha" and is_kill_kind(kind_of_card)) or not same:
            return ()
        return ((card_id, f"当【{g.kind_name(kind)}】打出"),)
