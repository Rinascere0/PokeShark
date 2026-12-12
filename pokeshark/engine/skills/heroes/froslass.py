"""雪妖女 (froslass)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

SNOW = "snow"
"""The pile over the hero's card in which its whole hand lies while it is worn as the armour (雪衣)."""


def worn(g, player_id: str) -> tuple[str, ...]:
    return g.pile(player_id, SNOW)


@register
class Xueyin(Skill):
    """雪隐: 回合结束阶段，你可将所有手牌当一张特殊的防具牌（锁定技，你不受任何除【南蛮入侵】和【万箭
    齐发】以外的非火焰伤害；你可以于回合外将其当【杀】或【闪】使用或打出，且此牌不可因其他方式被移出
    装备区）使用。若你如此做，在下个回合开始阶段，你弃置之，并摸等同于其中黑色牌数量的牌。"""

    id = "xueyin"
    offensive = True

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or worn(g, ev.who) or not g.hand(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "回合结束阶段，可以将所有手牌当一张特殊的防具牌使用；下个回合开始阶段弃置之，并摸等同于其中黑色牌数量的牌。")):
            return
        g.say(self, ev.who, f"将所有手牌（{len(g.hand(ev.who))}张）当一张特殊的防具牌使用", g.hand(ev.who))
        yield from g.to_pile(ev.who, SNOW, g.hand(ev.who))
        g.set_state(ev.who, "snow", True)

    def on_preparation(self, g, ev) -> AnyGenerator:
        cards = worn(g, ev.who)
        if not cards:
            return
        blacks = sum(1 for card_id in cards if g.color(card_id) == "black")
        g.say(self, ev.who, f"弃置此防具牌，摸等同于其中黑色牌数量的牌（{blacks}张）", cards)
        yield from g.discard(cards)
        g.set_state(ev.who, "snow", False)
        yield from g.draw(ev.who, blacks, self.name)

    def is_damage_prevented(self, g, ev) -> bool:
        if (ev.target != ev.who or not worn(g, ev.who) or ev.nature == "fire"
                or ev.kind in ("barbarians", "arrows")):
            return False
        return g.applies(self, ev.who, ev.source)

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        cards = worn(g, player_id)
        if g.in_own_turn(player_id) or kind not in ("sha", "shan") or not cards:
            return ()
        return ((cards[0], f"将防具牌（{len(cards)}张）当【{g.kind_name(kind)}】使用或打出"),)

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        cards = worn(g, player_id)
        g.say(self, player_id, f"于回合外将此防具牌当【{g.kind_name(kind)}】使用或打出", cards)
        for card_id in cards:
            g._discard_card(card_id)
        g.set_state(player_id, "snow", False)
        return cards[0] if cards else None
        yield  # noqa: RUF029


@register
class Baobao(Skill):
    """雹暴: 觉醒技，当你受到一次火焰伤害后，你可对伤害来源造成等量伤害，然后你失去【雪隐】，获得【冰魄】。"""

    id = "baobao"
    kind = "awaken"
    offensive = True

    def on_damaged(self, g, ev) -> AnyGenerator:
        if ev.nature != "fire" or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "受到了一次火焰伤害；可以对伤害来源造成等量伤害，然后失去【雪隐】，获得【冰魄】。")):
            return
        g.awaken(ev.who, self)
        g.lose(ev.who, "xueyin")
        g.gain(ev.who, "bingpo")
        if ev.source not in (None, ev.who) and g.alive(ev.source) and g.alive(ev.who):
            g.say(self, ev.who, f"对{g.name(ev.source)}造成{ev.amount}点伤害")
            yield from g.damage(ev.who, ev.source, int(ev.amount), skill=self)


@register
class Bingpo(Skill):
    """冰魄 (had after 雹暴): 锁定技，当你将受到一次不小于你的体力值的非火焰伤害时，防止之。"""

    id = "bingpo"
    kind = "locked"

    def is_damage_prevented(self, g, ev) -> bool:
        if ev.target != ev.who or ev.nature == "fire" or int(ev.amount) < g.hp_of(ev.who):
            return False
        return g.applies(self, ev.who, ev.source)
