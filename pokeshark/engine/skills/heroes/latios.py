"""拉帝欧斯 (latios)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

STAR = "star"


@register
class Liuxing(Skill):
    """流星: 每当你使用【杀】造成伤害时，你可展示一张手牌并进行一次判定，若两张牌类型、花色均不同，你可将
    其中一张收入手牌，另一张置于目标武将牌上方，称为【星】。其他角色每有一张【星】，你计算与其距离时便-1。"""

    id = "liuxing"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.kind != "sha" or not g.hand(ev.who) or not g.alive(ev.target):
            return
        if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}的【杀】造成了伤害；可展示一张手牌并进行一次判定。")):
            return
        shown = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="show"), self.name, "展示一张手牌。", g.hand(ev.who),
                                       category="show", pick="least")
        if not shown:
            return
        first = shown[0]
        yield from g.reveal(ev.who, first)
        second = yield from g.judge(ev.who, self.name)
        if second is None or g.finished:
            return
        if g.card_category(first) == g.card_category(second) or g.card_suit(first) == g.card_suit(second):
            g.say(self, ev.who, f"两张牌类型、花色并非均不同（{g.card_word(first)}与{g.card_word(second)}）", (first, second))
        else:
            keep = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="keep"), self.name,
                                        "两张牌类型、花色均不同：将其中一张收入手牌，另一张置于目标武将牌上方。",
                                        ((first, f"收入手牌：{g.card_word(first)}", "keep"),
                                         (second, f"收入手牌：{g.card_word(second)}", "keep")), pick="first")
            other = second if keep == first else first
            # the one kept goes to the hand, the card shown or the judgement card
            yield from g.obtain(ev.who, (keep,))
            g.say(self, ev.who, f"将{g.card_word(other)}置于{g.name(ev.target)}的武将牌上方，称为【星】", (other,))
            yield from g.to_pile(ev.target, STAR, (other,))
        # what was shown and not laid down goes back where it came from; the judgement card as any judgement card
        if g.in_resolving(first):
            g.take_back(ev.who, first)
        if g.in_resolving(second):
            yield from g._settle_judgment(ev.who, second)

    def mod_distance(self, g, ev) -> int:
        if ev.source != ev.who:
            return ev.value
        return int(ev.value) - len(g.pile(ev.target, STAR))


@register
class Xingqun(Skill):
    """星群: 限定技，回合开始阶段，你可减一点体力上限并弃置场上所有【星】，对所有被弃置【星】的角色造成
    与其【星】等量的伤害，然后立即结束回合并将武将牌翻面。"""

    id = "xingqun"
    kind = "limited"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        holders = tuple((seat, cards) for seat, cards in g.with_pile(STAR))
        if not holders or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, f"回合开始阶段，可以减1点体力上限，弃置场上所有【星】，对所有被弃置【星】的角色造成与其【星】等量的伤害，然后立即结束回合并将武将牌翻面。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "减1点体力上限，弃置场上所有的【星】")
        g.reduce_max_hp(ev.who, 1)
        for seat, cards in holders:
            if not g.alive(seat):
                continue
            g.say(self, ev.who, f"弃置{g.name(seat)}的{len(cards)}张【星】", cards)
            yield from g.discard(cards)
            if g.alive(seat) and not g.finished:
                yield from g.damage(ev.who, seat, len(cards), skill=self)
            if g.finished:
                return
        g.turn_over(ev.who)
        g.end_turn_now()
