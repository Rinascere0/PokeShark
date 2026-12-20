"""3D龙Z (porygonz)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

ANALYSIS = "analysis"


@register
class Xiazai(Skill):
    """下载: 回合开始阶段，你可指定一名你攻击距离以外的角色。若其手牌数大于装备区牌数，你获得其一张手牌；
    否则，你获得其装备区一张牌。"""

    id = "xiazai"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        far = tuple(seat for seat in g.seats(others_of=ev.who) if not g.in_attack_range(ev.who, seat)
                    and (g.hand(seat) or g.equipment(seat)))
        if not far:
            return
        if not (yield from g.ask_yes(self, ev.who, "回合开始阶段，可以指定一名攻击距离以外的角色：其手牌数大于装备区牌数则获得其一张手牌，否则获得其装备区一张牌。")):
            return
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name, "指定一名攻击距离以外的角色。",
                                      far, pick="enemy")
        if not seat:
            return
        holder = seat[0]
        if len(g.hand(holder)) > len(g.equipment(holder)) and g.hand(holder):
            g.say(self, ev.who, f"获得{g.name(holder)}一张手牌", private=True)
            yield from g.obtain(ev.who, (g.state.random_stream.choice(g.hand(holder)),))
        elif g.equipment(holder):
            chosen = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                            f"获得{g.name(holder)}装备区的一张牌。", g.equipment(holder), category="take", pick="most")
            if chosen:
                g.say(self, ev.who, f"获得{g.name(holder)}的{g.card_word(chosen[0])}", (chosen[0],))
                yield from g.obtain(ev.who, chosen)


@register
class Fenxi(Skill):
    """分析: 每回合限一次，摸牌阶段外获得牌后，你可将一张手牌背面置于其他角色处，称为【码】（每人一张，
    合计两张）。其使用或打出同花色牌时，你可弃置【码】令此牌无效。其结束回合时弃置其【码】。"""

    id = "fenxi"

    def _laid(self, g, player_id: str) -> int:
        return sum(len(cards) for _, cards in g.with_pile(ANALYSIS))

    def on_cards_obtained(self, g, ev) -> AnyGenerator:
        if (ev.how == "draw_phase" or not g.hand(ev.who) or g.times_used(ev.who, self.id, "turn")
                or self._laid(g, ev.who) >= 2):
            return
        seats = tuple(seat for seat in g.seats(others_of=ev.who) if not g.pile(seat, ANALYSIS))
        if not seats:
            return
        card_id = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                         "可将一张手牌背面置于一名其他角色处，称为【码】（每人一张，合计两张）。", g.hand(ev.who),
                                         category="put", pick="least", optional=True, word="不发动", want=True)
        if not card_id:
            return                                              # nothing laid: the turn's use is not spent
        g.count_use(ev.who, self.id, "turn")
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name, "置于一名其他武将牌上方。",
                                      seats, pick="enemy")
        if card_id and seat:
            g.say(self, ev.who, f"将一张手牌背面朝上置于{g.name(seat[0])}的武将牌上方")
            yield from g.to_pile(seat[0], ANALYSIS, card_id, face_down=True, seen_by=ev.who)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        """The holder's turn ends: its 码 goes to the discard pile."""
        seat = ev.player
        if seat == ev.who or g.finished or not g.alive(seat):
            return
        marks = g.pile(seat, ANALYSIS)
        if marks:
            g.say(self, ev.who, f"弃置{g.name(seat)}武将牌上方的牌", marks)
            yield from g.discard(marks)

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if ev.player == ev.who or not ev.cards:
            return
        marks = tuple(card_id for card_id in g.pile(ev.player, ANALYSIS)
                      if g.card_suit(card_id) == g.card_suit(ev.cards[0]))
        if not marks:
            return
        if (yield from g.ask_yes(self, ev.who, f"{g.name(ev.player)}使用或打出的牌与其武将牌上方的牌花色相同；可以令此牌失效，然后弃置其上方的牌。")):
            g.say(self, ev.who, f"令{g.card_word(ev.cards[0])}失效，弃置{g.name(ev.player)}武将牌上方的牌", marks)
            yield from g.discard(marks)
            ev.void = True
