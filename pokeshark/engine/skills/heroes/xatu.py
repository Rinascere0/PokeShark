"""预言鸟 (xatu)."""

from __future__ import annotations

from pokeshark.data.words import CARD_CATEGORY_LABELS
from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Yuzhi(Skill):
    """预知: 出牌阶段限一次，你可以声明一种牌的类型，然后从牌堆顶亮出两张牌。若其中有牌类型与声明相符，
    你可以将其中一张交给任意一名角色，且目标可以选择立即使用之。然后，你将剩余的牌以任意顺序至于牌堆顶
    或者弃牌堆。"""

    id = "yuzhi"
    limit = "play"
    ai_value = 40

    SAID = "其中有牌类型与声明相符；可以将其中一张交给任意一名角色，且目标可以选择立即使用之。"

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The declared kind is its own question, and the revealing follows it (a watershed: what can be given is
        known then).  What may be given and to whom are one 段 (2026-12-21, the user's rule: 遵从技能的顺序逻辑) --
        点 the card, a seat, 确定 -- and 取消 is that gift not made, the skill going on to the rest.  Where one
        card matches, whom is the only place of the 段; where none does, there is no 段.  A computer is asked the
        card (the way to choose none among its options, as it always was) and then whom."""
        # the fourth kind may be declared where the deck has it (the pack 万象天境, the draft's 7.8: 预知 新增环境类别可声明)
        kinds = dict(CARD_CATEGORY_LABELS)
        if g.environment_on():
            kinds["environment"] = "环境牌"
        said = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="say"), self.name, "声明一种牌的类型。",
                                    tuple((kind, word, kind) for kind, word in kinds.items()), pick="basic")
        shown = g.reveal_top(2, self.name)
        if not shown:
            return
        g.say(self, player_id, f"声明{kinds[said]}，亮出{g.named(shown)}", shown)
        left = list(shown)
        matching = tuple(card_id for card_id in shown if g.card_category(card_id) == said)
        card_id, seat = (matching[0] if matching else None), ()
        if len(matching) > 1:
            places = yield from self._give(g, player_id, (
                Slot.cards(f"{self.id}:give", self.name, self.SAID, matching, category="give", pick="least",
                           asked={"optional": True, "want": True}),
                Slot.seats(f"{self.id}:to", self.name, "交给一名角色。",
                           lambda before, named: g.seats() if before and before[0] else None, pick="ally")))
            if places is not None:
                card_id = places[0][0] if places[0] else None
                seat = places[1]
        elif matching:
            places = yield from self._give(g, player_id, (
                Slot.seats(f"{self.id}:to", self.name, self.SAID, g.seats(), pick="ally",
                           asked={"optional": True, "want": True}),))
            if places is not None:
                seat = places[0]
        if (card_id is not None and seat and g.in_resolving(card_id) and g.alive(seat[0])
                and (g.card_category(card_id) != "environment" or g.usable_now(seat[0], card_id))):
            # an environment card is handed over only where it may be set (the draft's 7.8: 须满足合法放置条件)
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

    def _give(self, g, player_id: str, slots: tuple[Slot, ...]) -> AnyGenerator:
        """The 段 of the gift: 取消 is the gift not made (the skill goes on to the rest), where the skill's own
        way out was its first question, the declared kind."""
        try:
            return (yield from g.ask_segment(self, player_id, *slots))
        except Declined:
            return None
