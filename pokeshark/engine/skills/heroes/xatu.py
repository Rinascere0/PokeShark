"""预言鸟 (xatu)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.data.words import CARD_CATEGORY_LABELS


@register
class Yuzhi(Skill):
    """预知: 出牌阶段限一次，你可以声明一种牌的类型，然后从牌堆顶亮出两张牌。若其中有牌类型与声明相符，
    你可以将其中一张交给任意一名角色，且目标可以选择立即使用之。然后，你将剩余的牌以任意顺序至于牌堆顶
    或者弃牌堆。"""

    id = "yuzhi"
    limit = "play"
    ai_value = 40

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        said = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="say"), self.name, "声明一种牌的类型。",
                                    tuple((kind, word, kind) for kind, word in CARD_CATEGORY_LABELS.items()), pick="basic")
        shown = g.reveal_top(2, self.name)
        if not shown:
            return
        g.say(self, player_id, f"声明{CARD_CATEGORY_LABELS[said]}，亮出{g.named(shown)}", shown)
        left = list(shown)
        matching = tuple(card_id for card_id in shown if g.card_category(card_id) == said)
        said = "其中有牌类型与声明相符；可以将其中一张交给任意一名角色，且目标可以选择立即使用之。"
        card_id, seat = None, ()
        if len(matching) > 1:
            # which of them: the question of this part of the skill, with 不发动 beside it (the third batch of 2026-12-20)
            chosen = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="give"), self.name, said, matching,
                                            category="give", pick="least", optional=True, want=True)
            if chosen:
                card_id = chosen[0]
                seat = yield from g.ask_seats(player_id, g.prompt_of(self, player_id, step="to"), self.name, "交给一名角色。",
                                              g.seats(), pick="ally")
        elif matching:
            # one card to give: whom is the question
            card_id = matching[0]
            seat = yield from g.ask_seats(player_id, g.prompt_of(self, player_id, step="to"), self.name, said,
                                          g.seats(), pick="ally", optional=True, want=True)
        if card_id is not None and seat and g.in_resolving(card_id) and g.alive(seat[0]):
            left.remove(card_id)
            g.say(self, player_id, f"将{g.card_word(card_id)}交给{g.name(seat[0])}", (card_id,))
            yield from g.obtain(seat[0], (card_id,))
            if card_id in g.hand(seat[0]) and (yield from g.ask_yes(
                    self, seat[0], f"获得了{g.card_word(card_id)}；可以立即使用之。", as_other=True)):
                targets = yield from g.ask_card_targets(seat[0], g.prompt_of(self, seat[0], step="use"), self.name,
                                                        f"将{g.card_word(card_id)}用于…", card_id)
                if targets is not None:
                    yield from g.use_card(seat[0], card_id, targets, said=False)
        top: list[str] = []
        for card_id in tuple(left):
            if not g.in_resolving(card_id):
                continue
            where = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="rest"), self.name,
                                         f"将{g.card_word(card_id)}置于牌堆顶或者弃牌堆。",
                                         (("top", "置于牌堆顶", "top"), ("discard", "置入弃牌堆", "discard")), pick="top")
            if where == "top":
                top.append(card_id)
            else:
                yield from g.discard((card_id,))
        if top:
            g.say(self, player_id, f"将{g.named(top)}置于牌堆顶", tuple(top))
            g.to_draw_pile(tuple(reversed(top)))
