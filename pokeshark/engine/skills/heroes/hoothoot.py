"""猫头夜鹰 (hoothoot)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import Visibility

FIVE = 5


@register
class Bumian(Skill):
    """不眠: 出牌阶段限一次，你可展示所有手牌，依次亮出牌堆顶至多五张牌，获得首张当前可使用的牌，
    其余弃置。若展示时没有可使用的手牌，你可立即使用获得的牌。"""

    id = "bumian"
    limit = "play"
    ai_value = 35

    def ai_want(self, view) -> bool:
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        return own.hand_count <= 2

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        hand = g.hand(player_id)
        nothing_usable = not any(g.usable_now(player_id, card_id) for card_id in hand)
        if hand:
            yield from g.show_hand(player_id)
        shown: list[str] = []
        taken: str | None = None
        while len(shown) < FIVE and not g.finished:
            drawn = g._draw_cards(1, self.name, judgment=True)
            if not drawn:
                break
            card_id = drawn[0]
            g.state.cards[card_id].visibility = Visibility.PUBLIC
            shown.append(card_id)
            g.say(self, player_id, f"亮出{g.card_word(card_id)}", (card_id,))
            yield from g.present("show", player_id, card_ids=(card_id,), label=f"{g.name(player_id)}亮出牌堆顶一张牌")
            if g.usable_now(player_id, card_id):
                taken = card_id
                break
        if shown and g.in_resolving(shown[-1]) and taken is not None:
            yield from g.obtain(player_id, (taken,))
            g.say(self, player_id, f"获得{g.card_word(taken)}，其余{len(shown) - 1}张置入弃牌堆", (taken,), private=True)
            for card_id in shown:
                if card_id != taken and g.in_resolving(card_id):
                    g._discard_card(card_id)
        elif shown:
            for card_id in shown:
                if g.in_resolving(card_id):
                    g._discard_card(card_id)
            g.say(self, player_id, "没有当前可以使用的牌，亮出的牌都置入弃牌堆")
        if taken is not None and nothing_usable and not g.finished and g.usable_now(player_id, taken):
            if not (yield from g.ask_yes(self, player_id, "展示的手牌中没有可以使用的牌；可以立即使用获得的牌。")):
                return
            targets = yield from g.ask_card_targets(player_id, g.prompt_of(self, player_id, step="use"), self.name,
                                                    f"将{g.card_word(taken)}用于…", taken)
            if targets is not None:
                yield from g.use_card(player_id, taken, targets, skill=self)
