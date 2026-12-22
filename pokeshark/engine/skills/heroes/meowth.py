"""喵喵 (meowth)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Shihuang(Skill):
    """拾荒: 每回合限两次，回合外装备牌因弃置进入弃牌堆后，你可判定，若为黑色且该牌仍在弃牌堆，获得之。"""

    id = "shihuang"

    def on_before_discard(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who) or ev.holder == ev.who or ev.taken or g.times_used(ev.who, self.id, "turn") >= 2:
            return
        if not (yield from g.ask_yes(self, ev.who, "一张装备牌将被弃置；可以进行一次判定，若为黑色且无人先取，获得此牌。")):
            return
        card_id = yield from g.judge(ev.who, self.name)
        if card_id is None or g.finished:
            return
        if g.in_resolving(card_id):
            yield from g._settle_judgment(ev.who, card_id)        # the judgement card goes to the discard pile, not lost in play
        if g.color(card_id) == "black" and not ev.taken:
            g.count_use(ev.who, self.id, "turn")
            g.say(self, ev.who, "判定为黑色，获得此牌")
            ev.taken = ev.who


@register
class Jubao(Skill):
    """聚宝: 出牌阶段使用装备牌后，你可从至多两名体力大于你的其他角色处各获得一张手牌。若此时手牌数大于
    体力上限，翻面并结束回合。"""

    id = "jubao"

    def on_equipped(self, g, ev) -> AnyGenerator:
        if not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY:
            return
        richer = tuple(seat for seat in g.seats(others_of=ev.who) if g.hp_of(seat) > g.hp_of(ev.who))
        if not richer:
            return
        try:
            (chosen,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="who"), self.name,
                           "使用了装备牌；可以从至多两名体力比你多的角色处各获得一张手牌。", richer,
                           least=1, most=2, pick="most", asked={"optional": True, "want": True}),
            )
        except Declined:
            return
        for seat in chosen:
            if g.hand(seat):
                yield from g.obtain(ev.who, (g.state.random_stream.choice(g.hand(seat)),))
        if g.alive(ev.who) and len(g.hand(ev.who)) > g.max_hp_of(ev.who):
            g.say(self, ev.who, f"手牌数（{len(g.hand(ev.who))}）超过体力上限，将武将牌翻面并立即结束回合")
            g.turn_over(ev.who)
            g.end_turn_now()
