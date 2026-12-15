"""沙奈朵 (gardevoir)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Tegong(Skill):
    """特攻: 每回合限一次，【杀】指定有手牌的目标后，你可随机展示其一张手牌。若与此杀花色相同，
    其不可用【闪】响应；否则弃置该牌。"""

    id = "tegong"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who:
            return
        g.set_flag(ev.who, "tegong", None)
        if ev.kind != "sha" or not ev.cards or not g.hand(ev.target):
            return
        if g.times_used(ev.who, self.id, "turn"):
            return
        if not (yield from g.ask_yes(self, ev.who, f"可以展示{g.name(ev.target)}一张手牌：若与此杀花色相同，其不可用【闪】响应；否则弃置该牌。")):
            return
        g.count_use(ev.who, self.id, "turn")
        card_id = g.state.random_stream.choice(g.hand(ev.target))
        yield from g.reveal(ev.target, card_id)
        if g.card_suit(card_id) == g.card_suit(ev.cards[0]):
            g.set_flag(ev.who, "tegong", ev.cards[0], until="turn")
            g.say(self, ev.who, "展示的牌与此杀花色相同，其不可用【闪】响应")
            g.take_back(ev.target, card_id)        # shown only: it is the target's again, not lost where it was shown
        else:
            g.say(self, ev.who, "展示的牌与此杀花色不同，弃置该牌")
            yield from g.discard((card_id,))

    def is_unavoidable(self, g, ev) -> bool:
        aimed = g.flag(ev.who, "tegong")
        return bool(aimed) and ev.source == ev.who and ev.kind == "sha" and ev.cards == (aimed,)


@register
class Gaoyin(Skill):
    """高音: 锁定技，你的【杀】对装备区有有效防具的角色造成的伤害+1。"""

    id = "gaoyin"
    kind = "locked"

    def mod_damage_amount(self, g, ev) -> int:
        if (ev.source != ev.who or ev.kind != "sha" or not ev.cards or g.armour(ev.target) is None
                or g.ignores_armour(ev.who) or not g.applies(self, ev.who, ev.target)):
            return ev.value
        return int(ev.value) + 1
