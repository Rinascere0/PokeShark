"""喵喵 (meowth)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Shihuang(Skill):
    """拾荒: 回合外，每当一张装备牌因弃置而将进入弃牌堆时，你可进行一次判定，若为黑色，你获得此牌。"""

    id = "shihuang"

    def on_before_discard(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who) or ev.holder == ev.who or ev.taken:
            return
        if not (yield from g.ask_yes(self, ev.who, "一张装备牌将被弃置；可以进行一次判定，若为黑色，获得此牌。")):
            return
        card_id = yield from g.judge(ev.who, self.name)
        if card_id is None or g.finished:
            return
        if g.in_resolving(card_id):
            yield from g._settle_judgment(ev.who, card_id)        # the judgement card goes to the discard pile, not lost in play
        if g.color(card_id) == "black":
            g.say(self, ev.who, "判定为黑色，获得此牌")
            ev.taken = ev.who


@register
class Jubao(Skill):
    """聚宝: 出牌阶段，当你使用装备牌时，你可以从所有体力比你多的角色分别获得一张手牌。然后，若此时你的
    手牌数超过体力上限，你须将武将牌翻面并立即结束回合。"""

    id = "jubao"

    def on_equipped(self, g, ev) -> AnyGenerator:
        if not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY:
            return
        richer = tuple(seat for seat in g.seats(others_of=ev.who) if g.hp_of(seat) > g.hp_of(ev.who))
        if not richer:
            return
        if not (yield from g.ask_yes(self, ev.who, "使用了装备牌；可以从每名体力比你多的角色各获得一张手牌。")):
            return
        for seat in richer:
            if g.hand(seat):
                yield from g.obtain(ev.who, (g.state.random_stream.choice(g.hand(seat)),))
        if g.alive(ev.who) and len(g.hand(ev.who)) > g.max_hp_of(ev.who):
            g.say(self, ev.who, f"手牌数（{len(g.hand(ev.who))}）超过体力上限，将武将牌翻面并立即结束回合")
            g.turn_over(ev.who)
            g.end_turn_now()
