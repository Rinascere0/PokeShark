"""拉帝欧斯 (latios)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

STAR = "star"

CAP_PER_HOLDER = 3
"""A character holds at most three 星 (the draft's 每人至多三张)."""


@register
class Liuxing(Skill):
    """流星: 【杀】对其他角色造成伤害后，你可展示一张手牌并判定。若两牌类别或花色不同，可获得其中一张并将
    另一张置于目标处，称为【星】（每人至多三张）。你计算与其的距离时减去其【星】数。"""

    id = "liuxing"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.kind != "sha" or not g.hand(ev.who) or not g.alive(ev.target)
                or len(g.pile(ev.target, STAR)) >= CAP_PER_HOLDER):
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
        if g.card_category(first) == g.card_category(second) and g.card_suit(first) == g.card_suit(second):
            g.say(self, ev.who, f"两张牌的类别和花色都相同（{g.card_word(first)}与{g.card_word(second)}）", (first, second))
        else:
            keep = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="keep"), self.name,
                                        "两牌类别或花色不同：将其中一张收入手牌，另一张置于目标武将牌上方，称为【星】。",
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
    """星群: 限定技，准备阶段，你可减1点体力上限并弃置场上全部【星】（至少一张），对各持有者造成等同于其
    失去【星】数的伤害，然后结束回合。"""

    id = "xingqun"
    kind = "limited"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        holders = tuple((seat, cards) for seat, cards in g.with_pile(STAR))
        if not holders or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "回合开始阶段，可减1点体力上限，弃置场上全部【星】，对各持有者造成等同于其失去【星】数的伤害，然后结束回合。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "减1点体力上限，弃置场上全部【星】")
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
        g.end_turn_now()
