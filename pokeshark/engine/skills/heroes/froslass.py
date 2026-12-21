"""雪妖女 (froslass)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

SNOW = "snow"
"""The pile over the hero's card: the hand laid there as 【雪】, one card each, spent one at a time."""


def worn(g, player_id: str) -> tuple[str, ...]:
    return g.pile(player_id, SNOW)


@register
class Xueyin(Skill):
    """雪隐: 结束阶段，若有手牌，你可将全部手牌置为【雪】。将受到非火焰伤害时，可弃置一张【雪】令伤害-1；
    回合外可将一张【雪】当【杀】或【闪】使用或打出。准备阶段，获得黑色【雪】并弃置其余【雪】。"""

    id = "xueyin"
    offensive = True

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or worn(g, ev.who) or not g.hand(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "结束阶段，可以将全部手牌置为【雪】。")):
            return
        g.say(self, ev.who, f"将全部手牌（{len(g.hand(ev.who))}张）置为【雪】", g.hand(ev.who))
        yield from g.to_pile(ev.who, SNOW, g.hand(ev.who))

    def on_preparation(self, g, ev) -> AnyGenerator:
        cards = worn(g, ev.who)
        if not cards:
            return
        black = tuple(card_id for card_id in cards if g.color(card_id) == "black")
        red = tuple(card_id for card_id in cards if g.color(card_id) == "red")
        if black:
            g.say(self, ev.who, f"获得{len(black)}张黑色【雪】", black)
            yield from g.obtain(ev.who, black, self.name)
        if red:
            g.say(self, ev.who, f"弃置其余【雪】（{len(red)}张）", red)
            yield from g.discard(red)

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.prevented or ev.nature == "fire" or int(ev.amount) <= 0:
            return
        cards = worn(g, ev.who)
        if not cards:
            return
        if not (yield from g.ask_yes(self, ev.who, f"将受到{ev.amount}点非火焰伤害，可以弃置一张【雪】令伤害-1。")):
            return
        g.say(self, ev.who, "弃置一张【雪】，伤害-1", (cards[0],))
        yield from g.discard(cards[0])
        ev.amount = int(ev.amount) - 1

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        cards = worn(g, player_id)
        if g.in_own_turn(player_id) or kind not in ("sha", "shan") or not cards:
            return ()
        return tuple((card_id, f"将一张【雪】当【{g.kind_name(kind)}】使用或打出") for card_id in cards)

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.say(self, player_id, f"于回合外将一张【雪】当【{g.kind_name(kind)}】使用或打出", (card_id,))
        g._discard_card(card_id)
        return card_id
        yield  # noqa: RUF029


@register
class Baobao(Skill):
    """雹暴: 觉醒技，首次受到火焰伤害后，你可对来源造成等量伤害，然后失去【雪隐】并获得【冰魄】。"""

    id = "baobao"
    kind = "awaken"
    offensive = True

    def on_damaged(self, g, ev) -> AnyGenerator:
        if ev.nature != "fire" or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "受到了一次火焰伤害；可以对来源造成等量伤害，然后失去【雪隐】，获得【冰魄】。")):
            return
        g.awaken(ev.who, self)
        g.lose(ev.who, "xueyin")
        g.gain(ev.who, "bingpo")
        if ev.source not in (None, ev.who) and g.alive(ev.source) and g.alive(ev.who):
            g.say(self, ev.who, f"对{g.name(ev.source)}造成{ev.amount}点伤害")
            yield from g.damage(ev.who, ev.source, int(ev.amount), skill=self)


@register
class Bingpo(Skill):
    """冰魄 (had after 雹暴): 每轮限一次，将受到不小于当前体力值的非火焰伤害时，你可弃置两张牌防止之。"""

    id = "bingpo"
    kind = "common"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if (ev.target != ev.who or ev.prevented or ev.nature == "fire"
                or int(ev.amount) < g.hp_of(ev.who) or g.times_used(ev.who, self.id, "round")):
            return
        areas = g.areas(ev.who)
        if len(areas) < 2:
            return
        # exactly two, or 不发动: an optional prompt for more than one keeps its least
        cards = yield from g.ask_cards(ev.who, f"{self.id}:pay", self.name,
                                       f"将受到{ev.amount}点不小于你体力值的非火焰伤害，可以弃置两张牌防止之。", areas,
                                       category="discard", pick="least", most=2, least=2, optional=True, word="不发动", want=True)
        if len(cards) < 2:
            return
        g.count_use(ev.who, self.id, "round")
        g.say(self, ev.who, "弃置两张牌，防止这次伤害", cards)
        yield from g.discard(cards)
        ev.prevented = True
