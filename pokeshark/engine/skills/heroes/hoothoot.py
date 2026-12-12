"""猫头夜鹰 (hoothoot)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import Visibility


@register
class Bumian(Skill):
    """不眠: 出牌阶段限一次，你可以展示所有手牌。若其中没有你当前可以使用的牌，你可以连续亮出牌堆顶的牌，
    直到亮出你当前可以使用的牌为止并获得此牌，再将其余以此法亮出的牌置入弃牌堆。"""

    id = "bumian"
    limit = "play"
    ai_value = 35

    def ai_want(self, view) -> bool:
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        return own.hand_count <= 2

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        hand = g.hand(player_id)
        if hand:
            yield from g.show_hand(player_id)
        if any(g.usable_now(player_id, card_id) for card_id in hand):
            g.say(self, player_id, "其中有当前可以使用的牌")
            return
        shown: list[str] = []
        while not g.finished:
            drawn = g._draw_cards(1, self.name, judgment=True)
            if not drawn:
                return
            card_id = drawn[0]
            g.state.cards[card_id].visibility = Visibility.PUBLIC
            shown.append(card_id)
            g.say(self, player_id, f"亮出{g.card_word(card_id)}", (card_id,))
            yield from g.present("show", player_id, card_ids=(card_id,), label=f"{g.name(player_id)}亮出牌堆顶一张牌")
            if g.usable_now(player_id, card_id):
                break
        if shown and g.in_resolving(shown[-1]):
            yield from g.obtain(player_id, (shown[-1],))
            g.say(self, player_id, f"获得{g.card_word(shown[-1])}，其余{len(shown) - 1}张置入弃牌堆", (shown[-1],), private=True)
            for card_id in shown[:-1]:
                if g.in_resolving(card_id):
                    g._discard_card(card_id)
