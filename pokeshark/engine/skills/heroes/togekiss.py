"""波克基斯 (togekiss)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import Visibility


@register
class Tianen(Skill):
    """天恩: 判定时，你可弃置一张牌，改为亮出牌堆顶两张牌，选择一张作为判定牌并获得另一张。"""

    id = "tianen"

    def on_before_judgement(self, g, ev) -> AnyGenerator:
        mine = g.areas(ev.who)
        if not mine:
            return
        lost = yield from g.ask_cards(ev.who, f"{self.id}:cost", self.name,
                                      "判定前，可以弃一张牌并改为亮出牌堆顶两张牌，将其中一张牌作为判定牌并获得另一张。", mine,
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if not lost:
            return
        yield from g.discard_of(ev.who, lost, self)
        shown = g._draw_cards(2, "天恩", judgment=True)
        if shown is None:
            return
        for card_id in shown:
            g.state.cards[card_id].visibility = Visibility.PUBLIC
        g.say(self, ev.who, f"亮出牌堆顶两张牌：{g.named(shown)}", tuple(shown))
        yield from g._present_action("judgement", ev.who, card_ids=tuple(shown), label="天恩 · 亮出牌堆顶两张牌")
        chosen = yield from g.ask_cards(ev.who, f"{self.id}:judge", self.name, "选择一张牌作为判定牌，另一张获得。", tuple(shown),
                                        category="judge", pick="least")
        if not chosen:
            return
        ev.card = chosen[0]
        other = next((card_id for card_id in shown if card_id != chosen[0]), None)
        if other is not None and g.in_resolving(other):
            g.say(self, ev.who, f"获得{g.card_word(other)}", (other,), private=True)
            yield from g.obtain(ev.who, (other,))


@register
class Qiangyun(Skill):
    """强运: 【杀】将造成伤害时，你可判定：红桃，回复1点体力或伤害+1；黑桃，摸一张牌或弃置目标一张牌。"""

    id = "qiangyun"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha":
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}的【杀】将造成伤害；可以进行一次判定。")):
            return
        g.say(self, ev.who, "进行一次判定")
        card = yield from g.judge(ev.who, self.name)
        if card is None or g.finished or not g.alive(ev.target):
            return
        suit = g.card_suit(card)
        if suit == "hearts":
            taken = yield from g.ask_one(ev.who, f"{self.id}:hearts", self.name, "判定为红桃。",
                                         (("heal", "回复一点体力", "heal"), ("more", "令此【杀】伤害+1", "more")),
                                         pick="heal" if g.hp_of(ev.who) < g.max_hp_of(ev.who) else "more")
            if taken == "heal":
                yield from g.heal(ev.who, 1)
            else:
                ev.amount = int(ev.amount) + 1
        elif suit == "spades":
            taken = yield from g.ask_one(ev.who, f"{self.id}:spades", self.name, "判定为黑桃。",
                                         (("draw", "摸一张牌", "draw"), ("discard", f"弃置{g.name(ev.target)}一张牌", "discard")),
                                         pick="draw")
            if taken == "draw":
                yield from g.draw(ev.who, 1, self.name)
            else:
                card_id = yield from g.name_card_of(ev.who, ev.target, f"{self.id}:take", self.name,
                                                    f"弃置{g.name(ev.target)}的一张牌。", want=False)
                if card_id is not None:
                    g.say(self, ev.who, f"弃置{g.name(ev.target)}的{g.card_word(card_id)}", (card_id,))
                    yield from g.discard((card_id,))
        if g.in_resolving(card):
            yield from g._settle_judgment(ev.who, card)     # the judgement card goes to the discard pile, not lost in play
